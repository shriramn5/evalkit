import { getRuntimeConfig } from "../config.js";

export default function AuthBanner() {
  const cfg = getRuntimeConfig();
  if (!cfg || cfg.auth_enabled) return null;
  return (
    <div className="banner warn">
      ⚠ Authentication is disabled for this EvalKit instance (config: auth.enabled=false).
      Anyone with network access can read and write eval entries.
    </div>
  );
}
