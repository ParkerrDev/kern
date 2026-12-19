"use strict";

const languages = (() => {
  const marks = {
    "Metal": "../mark.svg?v=183f61e9228e", Blood: "blood.svg", Bend: "bend.png", Lean: "lean.png", Zero: "zero.ico",
    Alien: "alien.svg", Gig: "gig.svg", Fire: "fire.svg", Omega: "omega.png", Koru: "koru.svg",
    Zed: "zed.png", Kova: "kova.png", Pomarlang: "pomarlang.svg",
    Agentica: "agentica.png", AICore: "aicore.png", AILANG: "ailang.svg", Astra: "astra.svg", Aver: "aver.svg",
    BHC: "bhc.svg", Calor: "calor.png", Clank: "clank.svg", Codong: "codong.png", Faber: "faber.svg",
    Goth: "goth.png", H0: "h0.svg", Hale: "hale.svg", Hot: "hot.svg", Intent: "intent.png", ilo: "ilo.svg", Kujo: "kujo.svg",
    "ll-lang": "lllang.svg", LLMLang: "llmlang.svg", Lom: "lom.svg", Lumen: "lumen.svg", Millipede: "millipede.svg",
    "Modula-9": "modula-9.svg", MoonBit: "moonbit.png", NanoLang: "nanolang.svg",
    "Omega (CathedralOS)": "omega-cathedral.png", Prove: "prove.png", Quod: "quod.png", Raptor: "raptor.png",
    Rattle: "rattle.png",
    SEMAPRAX: "semaprax.png", Sigil: "sigil.svg", Tacit: "tacit.svg", Truss: "truss.svg", Vera: "vera.png",
    Vow: "vow.png", With: "with.svg",
    C: "c.svg", "C++": "cplusplus.svg", Rust: "rust.svg", Swift: "swift.svg", Zig: "zig.svg",
    Go: "go.svg", Python: "python.svg", Ruby: "ruby.svg", Lua: "lua.svg", PHP: "php.svg",
    JavaScript: "javascript.svg", TypeScript: "typescript.svg", Kotlin: "kotlin.svg", Node: "nodejs.svg", Deno: "denojs.svg", Bun: "bun.svg",
    Haskell: "haskell.svg", HolyC: "holyc.png", D: "d.ico", Elixir: "elixir.svg", R: "r.svg",
    Cobalt: "co.png", Julia: "julia.svg", Dart: "dart.svg", Rails: "rails.svg", Mojo: "mojo.ico",
    Java: "java.svg", "C#": "csharp.svg", Crystal: "crystal.svg", Fortran: "fortran.svg",
    Nim: "nim.svg", OCaml: "ocaml.svg", Perl: "perl.svg", V: "vlang.svg",
    Codon: "codon.png", Scheme: "scheme.ico", Lisp: "lisp.svg",
    "Bash/Shell": "bash.svg", "F#": "fsharp.svg", "Visual Basic (.NET)": "visualbasic.svg",
    Scala: "scala.svg", AWK: "awk.svg", Vala: "vala.svg", Ada: "ada.svg", Pascal: "pascal.svg", Tcl: "tcl.svg",
    Assembly: 1, Mk: 2, "Objective-C": "objectivec.svg", CleverLang: 19
  };
  const aliases = {
    Strict: "Metal", Previous: "Metal", Prior: "Metal", Scan: "Metal", Stream: "Metal",
    SIMD: "Metal", Scalar: "Metal", Opt: "Metal", Default: "Metal", GCC: "C", Clang: "C",
    dust: "Rust", diskus: "Rust", dua: "Rust", ObjC: "Objective-C", ASM: "Assembly",
    "Common Lisp": "Lisp", "Visual Basic (.NET)": "Visual Basic (.NET)",
    "Zero-lang": "Zero", ZeroLang: "Zero", "Ruby on Rails": "Rails",
    "Omega (CathedralOS)": "Omega (CathedralOS)"
  };
  function mark(name) {
    if (Object.hasOwn(aliases, name)) return aliases[name];
    if (name === "Metal" || name.startsWith("Metal ")) return "Metal";
    const first = name.split(" ")[0];
    return aliases[first] || first;
  }

  function language(name) {
    const key = mark(name);
    return ["Bun", "Node", "Deno"].includes(key) ? "JavaScript" : key;
  }

  // URLSearchParams decodes raw plus signs as spaces. Accept both C++ and C%2B%2B.
  function peerName(query) {
    const name = query.get("compare");
    if (name === "Objective-C") return "ObjC";
    if (/^zero(?:-?lang)?$/i.test(name)) return "Zero";
    return name === "C  " ? "C++" : name;
  }

  function icon(name) {
    const key = mark(name);
    const path = marks[key];
    if (!path) return null;
    const sprite = typeof path === "number";
    const logo = document.createElement(sprite ? "i" : "img");
    logo.className = "lang-logo";
    logo.dataset.mark = key;
    logo.setAttribute("aria-hidden", "true");
    if (sprite) {
      logo.classList.add("sprite");
      logo.style.backgroundPosition = "center " + (path * 100 / 19) + "%";
    } else {
      logo.alt = "";
      logo.src = "logos/" + path;
    }
    return logo;
  }

  function label(element, name, text = name === "Zero" ? "ZeroLang" : name) {
    const logo = icon(name);
    element.replaceChildren();
    if (logo) element.append(logo);
    element.append(text);
  }

  // A tie or a lone measurement is not a win.
  function winner(values) {
    const valid = values.filter(Number.isFinite);
    const best = Math.min(...valid);
    return valid.length > 1 && valid.filter(n => n === best).length === 1 ? best : null;
  }
  // Recorded trials and their original labels stay available in the downloads.
  // Apply the current name to labels and matching dictionary keys in the UI.
  function present(value) {
    if (typeof value === "string") return value.replace(/\b(?:Kern|SlopLang|Slop)\b/g, "Metal");
    if (Array.isArray(value)) return value.map(present);
    if (value === null || typeof value !== "object") return value;
    return Object.fromEntries(Object.entries(value).map(([key, v]) => [present(key), present(v)]));
  }
  return {marks, mark, language, peerName, icon, label, winner, present};
})();
if (typeof module !== "undefined") module.exports = languages;
