"use strict";

const languages = (() => {
  const marks = {
    Kern: "../mark.svg", Blood: "blood.svg", Bend: "bend.png", Lean: "lean.png", Zero: "zero.ico",
    C: "c.svg", "C++": "cplusplus.svg", Rust: "rust.svg", Swift: "swift.svg", Zig: "zig.svg",
    Go: "go.svg", Python: "python.svg", Ruby: "ruby.svg", Lua: "lua.svg", PHP: "php.svg",
    JavaScript: "javascript.svg", Node: "nodejs.svg", Deno: "denojs.svg", Bun: "bun.svg",
    Haskell: "haskell.svg", HolyC: "holyc.png", D: "d.ico", Elixir: "elixir.svg", R: "r.svg",
    Cobalt: "co.png", Julia: "julia.svg", Dart: "dart.svg", Rails: "rails.svg", Mojo: "mojo.ico",
    Java: "java.svg", "C#": "csharp.svg", Crystal: "crystal.svg", Fortran: "fortran.svg",
    Nim: "nim.svg", OCaml: "ocaml.svg", Perl: "perl.svg", V: "vlang.svg",
    Codon: "codon.png", Scheme: "scheme.ico", Lisp: "lisp.svg",
    Assembly: 1, Mk: 2, "Objective-C": "objectivec.svg", CleverLang: 19
  };
  const aliases = {
    Strict: "Kern", Previous: "Kern", Prior: "Kern", Scan: "Kern", Stream: "Kern",
    SIMD: "Kern", Scalar: "Kern", Opt: "Kern", Default: "Kern", GCC: "C", Clang: "C",
    dust: "Rust", diskus: "Rust", dua: "Rust", ObjC: "Objective-C", ASM: "Assembly",
    "Zero-lang": "Zero", ZeroLang: "Zero", "Ruby on Rails": "Rails"
  };
  function mark(name) {
    if (Object.hasOwn(aliases, name)) return aliases[name];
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

  function label(element, name, text = name) {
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
  return {marks, mark, language, peerName, icon, label, winner};
})();
if (typeof module !== "undefined") module.exports = languages;
