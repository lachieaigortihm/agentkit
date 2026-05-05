import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  error: Error | null;
}

/**
 * Top-level error boundary.
 *
 * React error boundaries must be class components — there is no hook
 * equivalent for catching render-phase errors.  This one catches any
 * unhandled exception in the component tree below it and renders a plain
 * fallback rather than a blank white screen.
 */
export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    // In production a real logger (e.g. Sentry) would go here.
    console.error("[ErrorBoundary] Caught render error:", error, info);
  }

  override render(): ReactNode {
    if (this.state.error) {
      return (
        <div className="error-boundary" role="alert">
          <div className="error-boundary-box">
            <p className="error-boundary-title">Something went wrong</p>
            <p className="error-boundary-body">
              An unexpected UI error occurred. Try refreshing the page.
            </p>
            <details className="error-boundary-details">
              <summary>Technical details</summary>
              <pre className="error-boundary-pre">
                {this.state.error.message}
              </pre>
            </details>
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => window.location.reload()}
            >
              Reload
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
