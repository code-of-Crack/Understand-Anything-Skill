import { createApp } from "./app";
import { log } from "./utils";

export function main(): void {
  const app = createApp();
  log("demo booted");
  app.mount("#root");
}
