import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { CollapsibleCard } from "../components/CollapsibleCard";
import { featureTitle, toPin } from "./catalog";
import type { Feature } from "./catalog";
import { PinButton } from "./PinButton";
import { reveal, usePinTarget, useQuickPanel } from "./context";

interface FeatureCardProps {
  feature: Feature;
  defaultOpen?: boolean;
  contains?: string;
  children: ReactNode;
}

export function FeatureCard({ feature, defaultOpen = false, contains, children }: FeatureCardProps): JSX.Element {
  const [openSignal, setOpenSignal] = useState(0);
  const ref = useRef<HTMLDivElement>(null);
  const target = useQuickPanel()?.target ?? null;
  const title = featureTitle(feature);
  const { Icon } = feature;

  function show(): void {
    setOpenSignal((value) => value + 1);
    reveal(() => ref.current, "start");
  }

  usePinTarget(feature.id, show);

  useEffect(() => {
    if (contains !== undefined && target?.startsWith(contains)) {
      show();
    }
  }, [contains, target]);

  return (
    <div ref={ref} className="feature-card">
      <CollapsibleCard
        title={title}
        icon={<Icon size={16} />}
        color={feature.color}
        defaultOpen={defaultOpen}
        openSignal={openSignal}
        action={<PinButton pin={toPin(feature)} title={title} />}
      >
        {children}
      </CollapsibleCard>
    </div>
  );
}
