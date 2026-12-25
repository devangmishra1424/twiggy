/** The city for the pages that show it. Its code and the 3D library are fetched only then. Where
 * that fails, the page does without. */

import { Component, lazy, Suspense, type ReactNode } from "react";

import type { CityProps } from "./City";

const City = lazy(() => import("./City"));

class Quiet extends Component<{ children: ReactNode; onFail?: () => void }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch() {
    this.props.onFail?.();
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export const LazyCity = (props: CityProps) => (
  <Quiet onFail={props.onFail}>
    <Suspense fallback={null}>
      <City {...props} />
    </Suspense>
  </Quiet>
);
