export type State = "building" | "shipped" | "retiring" | "retired";
export type Build = "release" | "test";
export interface Declared {
  readonly name: string; readonly state: State; readonly default: boolean; readonly removal?: string;
}
export interface Registry { readonly features: readonly Declared[]; readonly removed: Readonly<Record<string, string>> }
export interface SetFlag { readonly name: string; readonly state: State; readonly value: boolean }
export class MalformedFlags extends Error {}
export class Flags {
  static fromSetting(setting: unknown, registry: Registry, build?: Build): { flags: Flags; warnings: string[] };
  on(name: string): boolean;
  set(): readonly SetFlag[];
}
