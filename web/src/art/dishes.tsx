/** One drawing for each kind of dish, seen from above. */

import type { ReactNode } from "react";

import {
  Chilli,
  Chopsticks,
  Cream,
  CurryLeaf,
  Drumstick,
  EggHalf,
  Full,
  Golden,
  Herbs,
  Lemon,
  Line,
  Pieces,
  Rice,
  Slices,
} from "./food";
import { dots, spread, strokes, type Point, type Random } from "./random";
import { BananaLeaf, Bowl, Dip, Kadai, Plate } from "./vessels";

type Draw = (random: Random) => ReactNode;

const biryani =
  (top: Draw): Draw =>
  (random) => (
    <Kadai>
      <Full color="#e9b44c" />
      <Rice random={random} colors={["#fff4d6", "#f2a63b", "#f9d98a"]} />
      <Line d={strokes(random, spread(random, 16, 64), 13)} color="#8a4a1d" width={2.6} />
      {top(random)}
      <Herbs random={random} n={16} />
      <CurryLeaf at={[62, 58]} turn={-30} />
      <CurryLeaf at={[74, 50]} turn={20} />
    </Kadai>
  );

const curry =
  (color: string, inside: Draw, { cream = false, pan = true } = {}): Draw =>
  (random) => {
    const Vessel = pan ? Kadai : Bowl;
    return (
      <Vessel>
        <Full color={color} />
        <Line d={dots(spread(random, 22, 68))} color="#fff" width={5} opacity={0.14} />
        {inside(random)}
        {cream && <Cream />}
        <Herbs random={random} n={18} />
      </Vessel>
    );
  };

const PEPPERS = ["#3f9142", "#d2301c", "#f0b429"];

const wok =
  (color: string, inside: Draw): Draw =>
  (random) => (
    <Bowl of="slate">
      <Full color={color} />
      {inside(random)}
      {PEPPERS.slice(0, 2).map((pepper) => (
        <Line
          key={pepper}
          d={strokes(random, spread(random, 7, 58), 11)}
          color={pepper}
          width={6}
        />
      ))}
      <Line d={dots(spread(random, 14, 62))} color="#cfe8b4" width={6} />
    </Bowl>
  );

const friedRice =
  (colors: string[], extra?: Draw): Draw =>
  (random) => (
    <>
      <Bowl>
        <Full color={colors[0]!} />
        <Rice random={random} colors={colors.slice(1)} />
        <Line d={dots(spread(random, 13, 64))} color="#4fa043" width={7.5} />
        <Line d={strokes(random, spread(random, 12, 62), 5)} color="#ee7c22" width={6} />
        {extra?.(random)}
      </Bowl>
      <Chopsticks />
    </>
  );

const noodles: Draw = (random) => {
  const loops = spread(random, 30, 44).map(([x, y]) => {
    const r = 14 + random() * 22;
    const from = random() * 6.3;
    const to = from + 2.6 + random() * 2;
    const point = (a: number) =>
      `${(x + r * Math.cos(a)).toFixed(1)} ${(y + r * Math.sin(a)).toFixed(1)}`;
    return `M${point(from)}A${r.toFixed(1)} ${r.toFixed(1)} 0 1 1 ${point(to)}`;
  });
  const half = loops.length / 2;
  return (
    <>
      <Bowl>
        <Full color="#a8641f" />
        {[loops.slice(0, half), loops.slice(half)].map((some, i) => (
          <g key={i}>
            <Line d={some.join("")} color="#8f5216" width={7} opacity={0.7} />
            <Line d={some.join("")} color={i ? "#f6cf7a" : "#e6ae4f"} width={4.6} />
          </g>
        ))}
        {PEPPERS.map((color) => (
          <Line
            key={color}
            d={strokes(random, spread(random, 6, 58), 14)}
            color={color}
            width={4.6}
          />
        ))}
        <Herbs random={random} n={14} color="#8ccf6a" />
      </Bowl>
      <Chopsticks />
    </>
  );
};

const dosa =
  (filling: string, dips: [string, string]): Draw =>
  (random) => (
    <BananaLeaf>
      <Dip at={[56, 58]} color={dips[0]} />
      <Dip at={[104, 48]} color={dips[1]} />
      <g transform="rotate(-16 100 118)">
        <rect x="22" y="98" width="158" height="50" rx="25" fill="#0b3a2a" opacity="0.3" />
        <ellipse cx="176" cy="117" rx="13" ry="24" fill={filling} />
        <Line d={dots(spread(random, 8, 12, [178, 117]))} color="#5a9e3f" width={3.5} />
        <path d="M46 92h126c10 10 10 40 0 50H46a25 25 0 0 1 0-50Z" fill="#e9a94b" />
        <Line
          d="M40 104c40-5 90-5 132-2M36 118c44-5 94-4 138 0M42 131c40-4 88-4 130 0"
          color="#b8691f"
          width={2.4}
          opacity={0.65}
        />
        <Line
          d={dots(spread(random, 26, 60).map(([x, y]): Point => [x + 4, 117 + (y - 100) * 0.32]))}
          color="#a8571a"
          width={4.5}
          opacity={0.45}
        />
        <path d="M46 92h126c10 10 10 40 0 50H46a25 25 0 0 1 0-50Z" fill="url(#roll)" />
      </g>
    </BananaLeaf>
  );

const idli: Draw = (random) => (
  <BananaLeaf>
    {(
      [
        [62, 72],
        [100, 56],
        [84, 104],
      ] as Point[]
    ).map((at) => (
      <g key={at[0]}>
        <Golden at={at} r={27} color="#fbfaf3" />
        <Line d={dots(spread(random, 12, 20, at))} color="#cfcabb" width={2.6} opacity={0.6} />
      </g>
    ))}
    <Dip at={[146, 118]} color="#d8762b" r={33} />
    <Line d={dots(spread(random, 8, 20, [146, 118]))} color="#f3c04a" width={5} />
    <Line d={strokes(random, spread(random, 6, 20, [146, 118]), 6)} color="#3f9142" width={3.4} />
    <Dip at={[148, 62]} color="#f4f2e6" />
  </BananaLeaf>
);

const vada: Draw = (random) => (
  <BananaLeaf>
    {(
      [
        [60, 78],
        [106, 64],
        [84, 120],
      ] as Point[]
    ).map((at) => (
      <g key={at[0]}>
        <Golden at={at} r={27} color="#c97f33" />
        <Line d={dots(spread(random, 16, 23, at))} color="#7c4313" width={3} opacity={0.5} />
        <circle cx={at[0]} cy={at[1]} r="8" fill="#5e3411" />
      </g>
    ))}
    <Dip at={[148, 112]} color="#d8762b" r={27} />
    <Dip at={[152, 58]} color="#f4f2e6" />
  </BananaLeaf>
);

const upma: Draw = (random) => (
  <BananaLeaf>
    <circle cx="100" cy="103" r="62" fill="#0b3a2a" opacity="0.15" />
    <circle cx="100" cy="99" r="62" fill="#f1dfae" />
    <circle cx="100" cy="99" r="62" fill="url(#shine)" />
    <Line d={dots(spread(random, 90, 57))} color="#fffaf0" width={5} />
    <Line d={dots(spread(random, 9, 50))} color="#4fa043" width={7.5} />
    <Line d={strokes(random, spread(random, 8, 50), 5)} color="#ee7c22" width={5.5} />
    <Line d="M78 78q8-9 14 0M118 92q9-8 13 2M92 124q8-9 15-1" color="#dda75a" width={7} />
    <CurryLeaf at={[124, 122]} turn={40} />
    <Chilli at={[82, 104]} turn={-20} />
  </BananaLeaf>
);

const lemonRice: Draw = (random) => (
  <BananaLeaf>
    <circle cx="96" cy="104" r="60" fill="#0b3a2a" opacity="0.25" />
    <circle cx="96" cy="99" r="60" fill="#f1c21b" />
    <circle cx="96" cy="99" r="60" fill="url(#depth)" />
    <g transform="translate(-4 -1)">
      <Rice random={random} colors={["#ffe566", "#fff6c4"]} r={54} />
      <Line d={dots(spread(random, 12, 48))} color="#c98a45" width={8} />
    </g>
    <CurryLeaf at={[72, 82]} turn={-35} />
    <CurryLeaf at={[116, 124]} turn={25} />
    <Chilli at={[110, 80]} turn={15} />
    <Lemon at={[158, 72]} />
  </BananaLeaf>
);

const jeeraRice: Draw = (random) => (
  <Bowl of="steel">
    <Full color="#efe6cd" />
    <Rice random={random} colors={["#fffdf5", "#f7efda"]} />
    <Line d={strokes(random, spread(random, 34, 66), 5)} color="#7a4a1e" width={2.6} />
    <Herbs random={random} n={12} />
  </Bowl>
);

const khichdi: Draw = (random) => (
  <Bowl>
    <Full color="#e8b93e" />
    <Line d={dots(spread(random, 80, 70))} color="#f8dc83" width={6} />
    <Line d={dots(spread(random, 9, 56))} color="#4fa043" width={7.5} />
    <Line d={strokes(random, spread(random, 8, 56), 5)} color="#ee7c22" width={6} />
    <Line d={strokes(random, spread(random, 16, 40), 4)} color="#7a4a1e" width={2.6} />
    <Chilli at={[104, 92]} turn={-25} />
    <CurryLeaf at={[82, 116]} turn={30} />
  </Bowl>
);

const GREENS = ["#2f7d3b", "#5aa545", "#8cc152"];

const Greens = ({ random, n = 16, r = 62 }: { random: Random; n?: number; r?: number }) =>
  GREENS.map((color) => (
    <Line key={color} d={strokes(random, spread(random, n, r), 15)} color={color} width={13} />
  ));

const paneerTikkaSalad: Draw = (random) => (
  <Bowl>
    <Full color="#3f8f42" />
    <Greens random={random} />
    <Slices
      at={[
        [66, 74],
        [138, 112],
        [92, 142],
      ]}
      color="#cf2f1f"
      inside="#f0705a"
    />
    <Pieces random={random} n={7} r={50} size={13} color="#ee8a2e" mark="#7a3410" />
    <Line d="M118 62a15 15 0 1 1-1 .5M66 112a14 14 0 1 1-1 .5" color="#c471a8" width={3.4} />
  </Bowl>
);

const quinoa: Draw = (random) => (
  <Bowl>
    <Full color="#d9c08a" />
    <Line d={dots(spread(random, 150, 70))} color="#f6e8bf" width={4.6} />
    <Line d={dots(spread(random, 30, 68))} color="#a5563a" width={4} />
    <Greens random={random} n={4} r={56} />
    <Slices
      at={[
        [64, 82],
        [132, 70],
        [116, 132],
      ]}
      color="#3f9142"
      inside="#d9efb9"
    />
    <Slices
      at={[
        [96, 60],
        [78, 126],
        [144, 106],
      ]}
      color="#cf2f1f"
      inside="#f0705a"
      r={11}
    />
    <Line d="M98 96l10 8M110 90l8 9" color="#b9733a" width={8} />
  </Bowl>
);

const sprouts: Draw = (random) => (
  <Bowl of="steel">
    <Full color="#8aa84a" />
    <Line d={dots(spread(random, 60, 68))} color="#c3d982" width={9.5} />
    <Line d={strokes(random, spread(random, 40, 66), 13)} color="#f4f8df" width={3} />
    <Line d={strokes(random, spread(random, 14, 60), 5)} color="#d2301c" width={6} />
    <Line d={strokes(random, spread(random, 12, 60), 7)} color="#b768a0" width={3.6} />
    <Herbs random={random} n={16} />
    <Lemon at={[136, 72]} />
  </Bowl>
);

const chickenBowl: Draw = (random) => (
  <Bowl>
    <Full color="#f0e6cb" />
    <Rice random={random} colors={["#fffdf5", "#e9dcb8"]} />
    <g clipPath="circle(78px at 100px 100px)">
      <path d="M100 100 22 60V0h90Z" fill="#3f8f42" />
      <g transform="translate(-34 -42)">
        <Greens random={random} n={7} r={34} />
      </g>
    </g>
    <Slices
      at={[
        [58, 128],
        [80, 146],
        [62, 154],
      ]}
      color="#cf2f1f"
      inside="#f0705a"
      r={12}
    />
    {[0, 1, 2, 3].map((i) => (
      <g key={i} transform={`translate(${104 + i * 15} ${70 + i * 16}) rotate(38)`}>
        <rect x="-30" y="-10" width="60" height="22" rx="10" fill="#2a0f00" opacity="0.25" />
        <rect x="-30" y="-13" width="60" height="22" rx="10" fill="#dc9a55" />
        <Line d="M-16-12l-5 20M-2-12l-5 20M12-12l-5 20" color="#6d3410" width={3.6} />
      </g>
    ))}
    <Lemon at={[130, 48]} />
  </Bowl>
);

const paratha: Draw = (random) => (
  <Plate of="steel">
    <Golden at={[90, 108]} r={60} color="#eec27a" />
    <Line d={dots(spread(random, 24, 52, [90, 108]))} color="#a8601f" width={10} opacity={0.45} />
    <Line d={dots(spread(random, 14, 46, [90, 108]))} color="#7c3f10" width={5} opacity={0.45} />
    <g transform="rotate(-14 88 106)">
      <rect x="76" y="96" width="26" height="22" rx="4" fill="#ffe27a" />
      <rect x="76" y="96" width="26" height="22" rx="4" fill="url(#shine)" />
    </g>
    <Dip at={[152, 56]} color="#fbfaf3" r={24} />
    <Dip at={[166, 108]} color="#b5371a" r={17} />
  </Plate>
);

const bhature: Draw = (random) => (
  <Plate of="steel">
    <Golden at={[70, 78]} r={46} color="#efc684" />
    <Golden at={[82, 128]} r={46} color="#e9b96e" />
    <Line d={dots(spread(random, 9, 34, [82, 128]))} color="#b06a24" width={8} opacity={0.3} />
    <Dip at={[144, 92]} color="#8a4317" r={38} />
    <Line d={dots(spread(random, 17, 27, [144, 92]))} color="#dba85c" width={10} />
    <Chilli at={[150, 150]} turn={-30} color="#3f9142" />
  </Plate>
);

const Bun = ({ at, inside, random }: { at: Point; inside: ReactNode; random: Random }) => (
  <g transform={`translate(${at[0]} ${at[1]}) rotate(-24)`}>
    <rect x="-36" y="-30" width="72" height="72" rx="24" fill="#2a0f00" opacity="0.22" />
    <rect x="-36" y="-34" width="72" height="72" rx="24" fill="#f7dfae" />
    {inside}
    <rect x="-36" y="-44" width="72" height="50" rx="24" fill="#d98f3d" />
    <rect x="-36" y="-44" width="72" height="50" rx="24" fill="url(#shine)" />
    <Line d={dots(spread(random, 6, 18, [0, -20]))} color="#fff3d6" width={3} opacity={0.6} />
  </g>
);

const vadaPav: Draw = (random) => (
  <Plate>
    {(
      [
        [74, 84],
        [132, 126],
      ] as Point[]
    ).map((at) => (
      <Bun
        key={at[0]}
        at={at}
        random={random}
        inside={
          <>
            <Golden at={[0, 14]} r={26} color="#dd9a3a" />
            <Line d="M-26 12q8 9 16 2t18 2 18-3" color="#4fa043" width={6} />
          </>
        }
      />
    ))}
    <Chilli at={[146, 58]} turn={-35} color="#3f9142" />
    <Line d={dots(spread(random, 16, 15, [62, 148]))} color="#b5371a" width={5} />
  </Plate>
);

const dabeli: Draw = (random) => (
  <Plate>
    {(
      [
        [74, 84],
        [132, 126],
      ] as Point[]
    ).map((at) => (
      <Bun
        key={at[0]}
        at={at}
        random={random}
        inside={
          <>
            <Golden at={[0, 14]} r={27} color="#a8431c" />
            <Line d={dots(spread(random, 14, 24, [0, 18]))} color="#d2214a" width={6} />
            <Line d={dots(spread(random, 9, 24, [0, 18]))} color="#d9a05a" width={6} />
          </>
        }
      />
    ))}
    <Line d={strokes(random, spread(random, 30, 20, [142, 58]), 7)} color="#f0b429" width={2.6} />
    <Line d={strokes(random, spread(random, 24, 17, [60, 146]), 7)} color="#f0b429" width={2.6} />
  </Plate>
);

const pavBhaji: Draw = (random) => (
  <Plate of="steel">
    <Dip at={[82, 112]} color="#c8431b" r={54} />
    <Line d={dots(spread(random, 30, 42, [82, 112]))} color="#e9762f" width={7} />
    <g transform="rotate(12 80 110)">
      <rect x="69" y="99" width="24" height="20" rx="4" fill="#ffe27a" />
      <rect x="69" y="99" width="24" height="20" rx="4" fill="url(#shine)" />
    </g>
    {(
      [
        [124, 50],
        [156, 96],
      ] as Point[]
    ).map(([x, y]) => (
      <g key={x} transform={`translate(${x} ${y}) rotate(35)`}>
        <rect x="-24" y="-21" width="50" height="48" rx="14" fill="#2a0f00" opacity="0.22" />
        <rect x="-25" y="-25" width="50" height="48" rx="14" fill="#dc9444" />
        <rect x="-25" y="-25" width="50" height="48" rx="14" fill="url(#shine)" />
      </g>
    ))}
    <Lemon at={[150, 148]} />
  </Plate>
);

const paniPuri: Draw = (random) => {
  const around = [0, 1, 2, 3, 4, 5].map((i): Point => {
    const angle = (i * Math.PI) / 3 + 0.3;
    return [100 + 57 * Math.cos(angle), 100 + 57 * Math.sin(angle)];
  });
  return (
    <Plate of="steel">
      <Dip at={[100, 100]} color="#5a8f2a" r={30} />
      {around.map((at) => (
        <g key={at[0]}>
          <Golden at={at} r={25} color="#e2a24a" />
          <circle cx={at[0]} cy={at[1]} r="13" fill="#7a4413" />
          <circle cx={at[0]} cy={at[1]} r="11.5" fill="#7fae35" />
          <Line d={dots(spread(random, 5, 8, at))} color="#f2d9a0" width={5} />
        </g>
      ))}
    </Plate>
  );
};

const bhel: Draw = (random) => (
  <Bowl>
    <Full color="#d9a860" />
    <Line d={dots(spread(random, 80, 70))} color="#fff3d9" width={9} />
    <Line d={strokes(random, spread(random, 50, 66), 9)} color="#f0b429" width={2.8} />
    <Line d={strokes(random, spread(random, 13, 60), 5)} color="#d2301c" width={7} />
    <Line d={dots(spread(random, 10, 60))} color="#b8743a" width={7} />
    <Line d={strokes(random, spread(random, 10, 60), 7)} color="#b768a0" width={3.6} />
    <Herbs random={random} n={24} />
  </Bowl>
);

const kathiRoll: Draw = (random) => (
  <Plate>
    {[-26, 26].map((shift) => (
      <g key={shift} transform={`translate(${100 + shift} ${100 + shift * 0.4}) rotate(-52)`}>
        <rect x="-66" y="-18" width="132" height="46" rx="20" fill="#2a0f00" opacity="0.2" />
        <rect x="-66" y="-23" width="132" height="46" rx="20" fill="#ecc078" />
        <Line
          d={dots(spread(random, 12, 46).map(([x, y]): Point => [x - 90, (y - 100) * 0.35]))}
          color="#a8601f"
          width={8}
          opacity={0.4}
        />
        <ellipse cx="58" cy="0" rx="12" ry="21" fill="#8f3f17" />
        <Line d={dots(spread(random, 6, 13, [58, 0]))} color="#5aa545" width={5.5} />
        <Line d={dots(spread(random, 5, 13, [58, 0]))} color="#c471a8" width={4.5} />
        <path d="M-66-4a20 20 0 0 1 20-20h40l8 47h-48a20 20 0 0 1-20-20Z" fill="#fbf7ec" />
        <Line d="M-44-22v44M-28-23v45M-12-23v46" color="#cf2f1f" width={2.4} opacity={0.5} />
        <rect x="-66" y="-23" width="132" height="46" rx="20" fill="url(#roll)" opacity="0.8" />
      </g>
    ))}
  </Plate>
);

const thali: Draw = (random) => (
  <Plate of="steel">
    <circle cx="100" cy="116" r="35" fill="#efe6cd" />
    <g transform="translate(0 16)">
      <Rice random={random} colors={["#fffdf5"]} r={31} />
    </g>
    <Dip at={[43, 92]} color="#e8b93e" r={24} />
    <Dip at={[69, 47]} color="#b5371a" r={24} />
    <Dip at={[122, 42]} color="#3f8f42" r={24} />
    <Dip at={[158, 84]} color="#fbfaf3" r={24} />
    <Golden at={[152, 142]} r={26} color="#f0cd86" />
    <Line d={dots(spread(random, 11, 21, [152, 142]))} color="#b06a24" width={4} opacity={0.6} />
    <Dip at={[50, 144]} color="#e07b28" r={21} />
  </Plate>
);

const fishFry: Draw = (random) => (
  <Plate>
    <Slices
      at={[
        [60, 52],
        [146, 152],
      ]}
      color="#b768a0"
      inside="#f3dcec"
      r={15}
    />
    {[-24, 24].map((shift) => (
      <g key={shift} transform={`translate(${100 + shift * 0.6} ${100 + shift}) rotate(-24)`}>
        <path
          d="M-62 4C-40-22 14-24 42 0l24-16c-3 12-3 22 0 34L42 6C14 32-40 30-62 4Z"
          fill="#2a0f00"
          opacity="0.25"
          transform="translate(2 5)"
        />
        <path
          d="M-62 4C-40-22 14-24 42 0l24-16c-3 12-3 22 0 34L42 6C14 32-40 30-62 4Z"
          fill="#cf7426"
        />
        <Line d="M-28-10l8 26M-10-14l8 31M8-13l8 27" color="#7a3410" width={4} opacity={0.75} />
        <Line
          d={dots(spread(random, 14, 34).map(([x, y]): Point => [x - 110, (y - 100) * 0.42 + 3]))}
          color="#8f2f12"
          width={3.6}
        />
        <circle cx="-46" cy="0" r="3.4" fill="#3a1500" />
        <path
          d="M-62 4C-40-22 14-24 42 0l24-16c-3 12-3 22 0 34L42 6C14 32-40 30-62 4Z"
          fill="url(#roll)"
          opacity="0.7"
        />
      </g>
    ))}
    <Lemon at={[148, 50]} />
    <CurryLeaf at={[52, 146]} turn={30} />
  </Plate>
);

const Crab = () => (
  <g transform="translate(100 102)">
    <g fill="none" stroke="#f0713f" strokeWidth="8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M-28 6l-24 2-6 14M-27 16l-20 10-2 14M-20 24l-12 16 3 11" />
      <path d="M28 6l24 2 6 14M27 16l20 10 2 14M20 24l12 16-3 11" />
      <path d="M-24-12-44-28M24-12 44-28" strokeWidth="10" />
    </g>
    {[-1, 1].map((side) => (
      <path
        key={side}
        transform={`scale(${side} 1)`}
        d="M40-24c-6-18 6-34 22-32l-8 14 16-6c4 16-12 30-30 24Z"
        fill="#e8562a"
      />
    ))}
    <ellipse rx="36" ry="28" fill="#e8562a" />
    <ellipse rx="36" ry="28" fill="url(#shine)" />
    <Line d="M-16-6q16 10 32 0M-20 6q20 12 40 0" color="#a22c0c" width={3} opacity={0.7} />
  </g>
);

const Prawns = ({ at }: { at: [...Point, turn: number][] }) =>
  at.map(([x, y, turn]) => (
    <g key={x} transform={`translate(${x} ${y}) rotate(${turn})`} fill="none" strokeLinecap="round">
      <path
        d="M-15 12a19 19 0 1 1 29 3"
        stroke="#2a0f00"
        strokeOpacity="0.25"
        strokeWidth="17"
        transform="translate(1 4)"
      />
      <path d="M-15 12a19 19 0 1 1 29 3" stroke="#f58455" strokeWidth="16" />
      <path
        d="M-19-3l-8-3M-10-15l-4-8M4-18l2-8M15-9l7-5M18 4l9 0"
        stroke="#c94f24"
        strokeWidth="2.6"
      />
      <path d="M-15 12a19 19 0 0 1 4-24" stroke="#ffc09c" strokeWidth="4" />
      <path d="M-15 13l-9 7M-14 14l-1 11" stroke="#e8562a" strokeWidth="6" />
    </g>
  ));

const brownie: Draw = (random) => (
  <Plate>
    <Line d="M30 118c30-34 50 26 78-8s34 34 62-8" color="#4a2210" width={5} />
    {(
      [
        [74, 84, -14],
        [126, 116, 10],
      ] as const
    ).map(([x, y, turn]) => (
      <g key={x} transform={`translate(${x} ${y}) rotate(${turn})`}>
        <rect x="-32" y="-26" width="64" height="64" rx="8" fill="#2a0f00" opacity="0.3" />
        <rect x="-32" y="-32" width="64" height="64" rx="8" fill="#57290f" />
        <Line
          d="M-20-14l14 6 10-8 16 8M-22 8l12-4 12 8 18-6M-14 22l16-4"
          color="#7d4220"
          width={3}
        />
        <rect x="-32" y="-32" width="64" height="64" rx="8" fill="url(#shine)" />
      </g>
    ))}
    <Line d={dots(spread(random, 16, 22, [140, 58]))} color="#57290f" width={4} />
  </Plate>
);

const custard: Draw = (random) => (
  <Bowl>
    <Full color="#f9dd85" />
    <Line
      d="M46 84q26-20 54 0t54 0M46 122q26-18 54 0t54 0"
      color="#fff0ba"
      width={7}
      opacity={0.8}
    />
    <Slices
      at={[
        [70, 70],
        [126, 128],
      ]}
      color="#f6edc9"
      inside="#fffbe9"
      r={14}
    />
    <Pieces random={random} n={6} r={52} size={9} color="#8fbf3f" shape="ball" />
    <Pieces random={random} n={4} r={42} size={9} color="#e5543b" />
    <Line d={dots(spread(random, 20, 62))} color="#c2183c" width={7} />
  </Bowl>
);

const gulabJamun: Draw = () => (
  <Bowl>
    <Full color="#d98a26" />
    <Line d="M44 78q14-26 44-32" color="#fff" width={6} opacity={0.35} />
    {(
      [
        [76, 78],
        [126, 82],
        [100, 126],
        [58, 116],
        [144, 124],
      ] as Point[]
    ).map((at) => (
      <g key={at[0]}>
        <Golden at={at} r={24} color="#7a3512" />
        <ellipse cx={at[0] - 8} cy={at[1] - 10} rx="6" ry="4" fill="#fff" opacity="0.55" />
      </g>
    ))}
  </Bowl>
);

const rasmalai: Draw = (random) => (
  <Bowl>
    <Full color="#fbeec4" />
    <Line d="M48 70q24-24 60-20M60 150q40 18 76-10" color="#fff" width={6} opacity={0.8} />
    {(
      [
        [72, 82],
        [128, 86],
        [100, 132],
      ] as Point[]
    ).map((at) => (
      <Golden key={at[0]} at={at} r={29} color="#fbe08d" />
    ))}
    <Line d={strokes(random, spread(random, 24, 60), 6)} color="#7fae35" width={4.4} />
    <Line d={strokes(random, spread(random, 14, 62), 9)} color="#e0561c" width={2.2} />
  </Bowl>
);

const chikki: Draw = (random) => (
  <Plate>
    {(
      [
        [70, 74, -10],
        [128, 82, 12],
        [84, 130, 6],
        [140, 138, -14],
      ] as const
    ).map(([x, y, turn]) => (
      <g key={x} transform={`translate(${x} ${y}) rotate(${turn})`}>
        <rect x="-28" y="-18" width="56" height="44" rx="6" fill="#2a0f00" opacity="0.25" />
        <rect x="-28" y="-22" width="56" height="44" rx="6" fill="#b8651b" />
        <Line
          d={dots(spread(random, 15, 23, [0, 0]).map(([a, b]): Point => [a, b * 0.72]))}
          color="#f0cf96"
          width={9}
        />
        <rect x="-28" y="-22" width="56" height="44" rx="6" fill="url(#shine)" />
      </g>
    ))}
  </Plate>
);

const paneer: Draw = (random) => <Pieces random={random} n={8} size={13} color="#fdf3d8" />;
const chicken =
  (color: string, n = 7): Draw =>
  (random) => <Pieces random={random} n={n} size={14} color={color} shape="chunk" />;

/** The first pattern that fits the name wins, so a new kind of dosa still looks like a dosa. */
export const DISHES: [RegExp, Draw][] = [
  [
    /egg biryani/,
    biryani(() => [
      <EggHalf key="1" at={[124, 82]} turn={20} />,
      <EggHalf key="2" at={[88, 126]} turn={-25} />,
    ]),
  ],
  [
    /chicken biryani/,
    biryani(() => [
      <Drumstick key="1" at={[112, 84]} turn={-35} />,
      <Drumstick key="2" at={[92, 128]} turn={15} />,
    ]),
  ],
  [/mutton biryani/, biryani(chicken("#6d3015", 6))],
  [
    /paneer biryani/,
    biryani((random) => <Pieces random={random} n={7} size={12} color="#fbe3ae" mark="#a8571a" />),
  ],
  [
    /biryani|pulao/,
    biryani((random) => [
      <Line key="1" d={dots(spread(random, 14, 60))} color="#4fa043" width={9} />,
      <Line key="2" d={strokes(random, spread(random, 12, 58), 8)} color="#ee7c22" width={8} />,
      <Line key="3" d="M78 84q9-10 15 0M116 118q9-9 14 2" color="#e2b36b" width={7} />,
    ]),
  ],

  [
    /chilli paneer/,
    wok("#a5290f", (random) => <Pieces random={random} n={9} size={13} color="#f3a94e" />),
  ],
  [
    /kung pao|chilli chicken/,
    wok("#7f2a0d", (random) => [
      <Pieces key="1" random={random} n={8} size={13} color="#b9622a" shape="chunk" />,
      <Line key="2" d={dots(spread(random, 14, 60))} color="#eec389" width={8.5} />,
    ]),
  ],
  [
    /manchurian/,
    wok("#6b2a10", (random) => (
      <Pieces random={random} n={8} size={16} color="#a5501f" shape="ball" />
    )),
  ],
  [/noodle|chow ?mein/, noodles],
  [
    /egg fried rice/,
    friedRice(["#e3bd78", "#fff1cf", "#f3d693"], (random) => (
      <Line d={strokes(random, spread(random, 14, 62), 9)} color="#ffc933" width={9} />
    )),
  ],
  [
    /schezwan/,
    friedRice(["#c4501d", "#f08a45", "#f9b377"], () => <Chilli at={[84, 112]} turn={20} />),
  ],
  [/fried rice/, friedRice(["#e3bd78", "#fff1cf", "#f3d693"])],

  [/brownie|cake/, brownie],
  [/custard|kheer/, custard],
  [/gulab/, gulabJamun],
  [/chikki/, chikki],
  [/rasmalai|rasgulla/, rasmalai],

  [/chicken bowl/, chickenBowl],
  [/khichdi|pongal/, khichdi],
  [/tikka salad/, paneerTikkaSalad],
  [/quinoa|salad/, quinoa],
  [/sprout/, sprouts],

  [/bhature|puri bhaji/, bhature],
  [/paratha|roti|naan|kulcha/, paratha],
  [
    /dal/,
    curry(
      "#7d3f1c",
      (random) => <Line d={dots(spread(random, 60, 68))} color="#a2602f" width={8} />,
      { cream: true },
    ),
  ],
  [/jeera rice/, jeeraRice],
  [
    /kadai paneer/,
    curry("#c2481a", (random) => [
      <Line key="1" d={strokes(random, spread(random, 8, 58), 15)} color="#3f9142" width={8} />,
      <Line key="2" d={strokes(random, spread(random, 6, 54), 15)} color="#d9a21c" width={8} />,
      <g key="3">{paneer(random)}</g>,
    ]),
  ],
  [/paneer/, curry("#e2702a", paneer, { cream: true })],
  [/butter chicken/, curry("#e6722b", chicken("#c35a24"), { cream: true })],
  [
    /chettinad/,
    curry("#6f2c10", (random) => [
      <g key="1">{chicken("#8f4a1f")(random)}</g>,
      <CurryLeaf key="2" at={[70, 70]} turn={-30} />,
      <CurryLeaf key="3" at={[132, 122]} turn={35} />,
      <Chilli key="4" at={[120, 68]} turn={25} />,
    ]),
  ],
  [/crab/, curry("#b5330f", () => <Crab />)],
  [
    /prawn|shrimp/,
    curry("#e08a2c", () => [
      <Prawns
        key="1"
        at={[
          [68, 78, 10],
          [122, 66, 70],
          [140, 116, 150],
          [94, 130, 230],
          [98, 96, 320],
        ]}
      />,
      <CurryLeaf key="2" at={[60, 122]} turn={50} />,
    ]),
  ],
  [/fish curry/, curry("#d2681f", chicken("#f0d2a4", 5))],
  [/mutton|rogan|chicken curry/, curry("#8f2310", chicken("#6d2a12"))],

  [/mysore/, dosa("#e9b93a", ["#c5341a", "#f4f2e6"])],
  [/dosa|uttapam/, dosa("#f3cf5b", ["#f4f2e6", "#d8762b"])],
  [/idli/, idli],
  [/vada pav/, vadaPav],
  [/vada/, vada],
  [/upma|poha/, upma],
  [/lemon rice|curd rice/, lemonRice],
  [/thali/, thali],

  [/bhel|chaat|sev/, bhel],
  [/roll|wrap|frankie/, kathiRoll],
  [/dabeli/, dabeli],
  [/pani puri|gol ?gappa/, paniPuri],
  [/pav bhaji/, pavBhaji],
  [/fish|fry/, fishFry],
  [/rice/, jeeraRice],
  [/chicken/, curry("#c65a1e", chicken("#a4501f"))],
];

export const mixedVeg = curry("#d28a2c", (random) => [
  <Line key="1" d={dots(spread(random, 14, 60))} color="#4fa043" width={9} />,
  <Line key="2" d={strokes(random, spread(random, 12, 58), 9)} color="#ee7c22" width={8} />,
]);
