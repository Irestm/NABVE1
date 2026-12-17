import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";
import "./ErrorBoundary.css";
import { t } from "../i18n";

interface ErrorBoundaryProps {
  label: string;
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error(`[ErrorBoundary] ${this.props.label}:`, error, info.componentStack);
  }

  private readonly handleRetry = (): void => {
    this.setState({ error: null });
  };

  override render(): ReactNode {
    const { error } = this.state;
    if (error === null) {
      return this.props.children;
    }
    return (
      <div className="error-boundary" role="alert">
        <p className="error-boundary__title">{t("Раздел «")}{this.props.label}{t("» не загрузился")}</p>
        <p className="error-boundary__message">{error.message || t("Неизвестная ошибка")}</p>
        <button type="button" className="error-boundary__retry" onClick={this.handleRetry}>
          {t("Повторить")}
        </button>
      </div>
    );
  }
}
