import { formatName } from "./utils";

export class App {
  constructor(private readonly name: string) {}

  mount(selector: string): void {
    const node = document.querySelector(selector);
    if (node) node.textContent = formatName(this.name);
  }
}

export function createApp(): App {
  return new App("demo");
}
