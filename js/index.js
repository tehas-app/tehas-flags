// Feature flags for tehas programs (tehas-standard v3, contracts C11).
// A repository records its features in .tehas/features.toml and generates
// its registry from it (python3 -m tehas_flags generate --js <path>). A
// program parses its own settings and hands its flag values, with that
// registry, to Flags.fromSetting; this module reads no file.

/** The flag values are malformed: the shell prints the message and exits 78. */
export class MalformedFlags extends Error {
  constructor(message) {
    super(message);
    this.name = "MalformedFlags";
  }
}

export class Flags {
  #values;
  #set;

  /**
   * Builds the flags from a program's flag setting.
   * @param setting the parsed [flags] value, by feature name; null or undefined when absent
   * @param registry the repository's generated REGISTRY
   * @param build "release", or "test" for a debug or lab build, which may turn a building feature on
   * @returns {{flags: Flags, warnings: string[]}} warnings go to stderr, after "<program>: "
   * @throws MalformedFlags when a value is not a boolean, the setting is not a table,
   *   or a release turns a building feature on
   */
  static fromSetting(setting, registry, build = "release") {
    const declared = new Map(registry.features.map((f) => [f.name, f]));
    const values = new Map(registry.features.map((f) => [f.name, f.default]));
    if (setting === null || setting === undefined) setting = {};
    if (typeof setting !== "object" || Array.isArray(setting)) {
      throw new MalformedFlags("malformed settings: flags must be a table");
    }
    const set = [];
    const warnings = [];
    for (const name of Object.keys(setting).sort()) {
      let value = setting[name];
      const f = declared.get(name);
      if (f === undefined) {
        const gone = Object.hasOwn(registry.removed, name)
          ? ` (removed in ${registry.removed[name]})` : "";
        warnings.push(`warning: unknown flag ${name}${gone}, ignored`);
        continue;
      }
      if (typeof value !== "boolean") {
        throw new MalformedFlags(`malformed settings: flag ${name} must be true or false`);
      }
      if (f.state === "building" && value && build !== "test") {
        throw new MalformedFlags(
          `malformed settings: flag ${name} is still being built; only a test build turns it on`);
      }
      if (f.state === "retired") {
        warnings.push(`warning: flag ${name} is retired and always ${f.default}; remove it from settings`);
        value = f.default;
      } else if (f.state === "retiring") {
        warnings.push(`warning: flag ${name} is retiring and goes in ${f.removal}; remove it from settings`);
      }
      values.set(name, value);
      set.push(Object.freeze({ name, state: f.state, value }));
    }
    return { flags: new Flags(values, set), warnings };
  }

  constructor(values, set) {
    this.#values = values;
    this.#set = Object.freeze(set);
    Object.freeze(this);
  }

  /** Whether a feature is on. A name not in the registry is a bug: it throws. */
  on(name) {
    if (!this.#values.has(name)) throw new RangeError(`flag ${name} is not in the registry`);
    return this.#values.get(name);
  }

  /** The flags the setting set, in name order, with state and value: for doctor. */
  set() {
    return this.#set;
  }
}
