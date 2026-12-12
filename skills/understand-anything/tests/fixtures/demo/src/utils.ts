export function log(message: string): void {
  console.log(`[demo] ${message}`);
}

export function formatName(name: string): string {
  return name.trim().toUpperCase();
}
