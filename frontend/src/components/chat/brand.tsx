import { Icon } from "./icon";

const name = "Chat";
const suffix = "Quest";

export const BRAND_NAME = `${name}${suffix}`;

export function Brand({ size = 34 }: { size?: number }) {
  return (
    <span className="brand">
      <Icon name="gamepad" size={size} />
      <span>{name}<span className="brand-suffix">{suffix}</span></span>
    </span>
  );
}
