import { api } from "./api/client.js";

let _runtimeConfig = null;

export async function loadRuntimeConfig() {
  _runtimeConfig = await api.getConfig();
  return _runtimeConfig;
}

export function getRuntimeConfig() {
  return _runtimeConfig;
}
