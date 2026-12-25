/** For browsers that can't turn speech into words: records it, and our server has it written down.
 * To `hear.ts` it looks like the browser's own speech recognition. */

import { ApiError, call } from "../api/client";
import { store } from "../store";

const LOOK = 50; // Everything here is in milliseconds.
const PAUSE = 1400; // They are done.
const PATIENCE = 7000; // for the first word
const LONGEST = 20_000;
const LONGEST_ANSWER = 30_000;
const SHORTEST_WORD = 3 * LOOK; // Anything shorter is a click.

export const canRecord = "MediaRecorder" in window && Boolean(navigator.mediaDevices?.getUserMedia);

/** What it is doing, as there are no words to show before the end. */
export const recorderIs = store<"waiting" | "hearing" | "writing">("waiting");

export class Recorder extends EventTarget {
  lang = "en-IN";
  interimResults = false; // There are none.
  private finish = () => {};
  private over = new AbortController();

  start() {
    recorderIs.set("waiting");
    this.run()
      .catch((problem: Error) => this.tell("error", whatWentWrong(problem)))
      .finally(() => {
        recorderIs.set("waiting");
        this.tell("end", {});
      });
  }

  /** They are done. */
  stop() {
    this.finish();
  }

  /** They changed their mind. */
  abort() {
    this.over.abort();
    this.finish();
  }

  private async run() {
    const microphone = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    const recording = await this.record(microphone).finally(() => {
      for (const track of microphone.getTracks()) track.stop();
    });
    if (!recording || this.over.signal.aborted) return;

    recorderIs.set("writing");
    const tooLong = window.setTimeout(() => this.over.abort(), LONGEST_ANSWER);
    const { text, is_sure } = await call<{ text: string; is_sure: boolean }>(
      "POST",
      `/api/chat/speech?language=${this.lang.slice(0, 2)}`,
      recording,
      { signal: this.over.signal },
    ).finally(() => window.clearTimeout(tooLong));
    if (!text) return;
    this.tell("result", { results: [[{ transcript: text }]] });
    if (!is_sure) this.tell("error", { error: "unsure" });
  }

  /** What they said, up to the pause after it. Null if nobody spoke. */
  private async record(microphone: MediaStream): Promise<Blob | null> {
    if (this.over.signal.aborted) return null;
    // Only now, as some browsers let no sound pass before a page may use the microphone.
    const sound = new AudioContext();
    void sound.resume();
    const meter = sound.createAnalyser();
    sound.createMediaStreamSource(microphone).connect(meter);
    const wave = new Float32Array(meter.fftSize);
    const levels: number[] = []; // one for every look, from the first sound on
    let looks = 0;

    const recorder = new MediaRecorder(microphone, { audioBitsPerSecond: 32_000 });
    const parts: Blob[] = [];
    recorder.addEventListener("dataavailable", ({ data }) => parts.push(data));
    this.finish = () => recorder.state !== "inactive" && recorder.stop();
    const timer = window.setInterval(() => {
      meter.getFloatTimeDomainData(wave);
      const level = Math.sqrt(wave.reduce((sum, x) => sum + x * x, 0) / wave.length);
      if (level || levels.length) levels.push(level);
      const time = ++looks * LOOK;
      const { hasSpoken, silence } = judge(levels);
      recorderIs.set(hasSpoken ? "hearing" : "waiting");
      if (hasSpoken ? silence >= PAUSE || time >= LONGEST : time >= PATIENCE) this.finish();
    }, LOOK);
    try {
      await new Promise((done, broken) => {
        recorder.addEventListener("stop", done);
        recorder.addEventListener("error", broken);
        recorder.start();
      });
    } finally {
      window.clearInterval(timer);
      void sound.close();
    }
    // Without any level at all, the meter doesn't work here, and the server has to find out.
    const isWorthIt = judge(levels).hasSpoken || !levels.length;
    return isWorthIt ? new Blob(parts, { type: recorder.mimeType }) : null;
  }

  private tell(type: "result" | "error" | "end", what: object) {
    this.dispatchEvent(Object.assign(new Event(type), what));
  }
}

/** Speech is what stands out from the rest of the recording, the quiet after it included. So it
 * doesn't matter how loud the room is, nor whether they spoke at once. */
function judge(levels: number[]) {
  const enough = Math.max(0.01, 3 * Math.min(...levels), Math.max(...levels) / 8);
  const loud = levels.filter((level) => level > enough);
  const last = levels.findLastIndex((level) => level > enough);
  return {
    hasSpoken: loud.length * LOOK >= SHORTEST_WORD,
    silence: (levels.length - 1 - last) * LOOK,
  };
}

function whatWentWrong(problem: Error) {
  if (problem instanceof ApiError) return { error: "server", message: problem.message };
  if (problem.name === "NotAllowedError") return { error: "not-allowed" };
  if (problem.name === "NotFoundError") return { error: "audio-capture" };
  return { error: "recorder" };
}
