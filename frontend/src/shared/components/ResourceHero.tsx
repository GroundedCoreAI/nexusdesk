import { useId, type ReactNode } from 'react';
import '../../styles/resource-center.css';

export interface ResourceHeroProps {
  title: string;
  description: string;
  icon: ReactNode;
  art?: string;
}

export function ResourceHero({ title, description, icon, art }: ResourceHeroProps) {
  const titleId = useId();
  return <section className="rc-hero" aria-labelledby={titleId}>
    <span className="rc-hero-icon" aria-hidden>{icon}</span>
    <div className="rc-hero-copy"><h1 id={titleId}>{title}</h1><p>{description}</p></div>
    <div className="rc-hero-art" aria-hidden>
      {art ? <img src={art} alt="" /> : <span className="rc-hero-object">{icon}</span>}
    </div>
  </section>;
}
