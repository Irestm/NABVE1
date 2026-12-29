interface ProgressBarProps {
  percent: number;
  label: string;
}

export function ProgressBar({ percent, label }: ProgressBarProps): JSX.Element {
  return (
    <div
      className="ql-progress"
      role="progressbar"
      aria-label={label}
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div className="ql-progress__fill" style={{ width: `${percent}%` }} />
    </div>
  );
}
