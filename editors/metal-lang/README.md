# Metal Lang for VS Code

[Download the extension](https://metal-lang.org/downloads/metal-lang.vsix), then run **Extensions: Install from VSIX** in the command palette and select the downloaded file. Open a `.metl` file or try the [blend function](samples/mix.metl) and [stream reader](samples/runs.metl).

The extension adds TextMate highlighting for functions, contracts, laws, tasks and procedures. It registers only `.metl`. The language ID is `metal-lang` and the scope is `source.metal-lang`. For older projects, add `"*.mlang": "metal-lang"` to your workspace's `files.associations` setting.

## GitHub Linguist

The proposed name **Metal Lang** keeps GitHub's existing Metal shading language and Wavefront Material associations intact. Local highlighting works independently of GitHub's [usage requirements](https://github.com/github-linguist/linguist/blob/main/CONTRIBUTING.md#language-extension-and-filename-usage-requirements).

From the repository root, run `ruby tests/linguist.rb` with the `github-linguist` gem installed to test the proposed registration in memory. To check the grammar with VS Code's tokenizer, run the following commands from the repository root.

```sh
npm install --prefix build/textmate vscode-oniguruma vscode-textmate
NODE_PATH=build/textmate/node_modules node tests/textmate.cjs
```

To build a VSIX, run `vsce package --no-dependencies` in this directory with [vsce](https://github.com/microsoft/vscode-vsce) installed.

The [MIT license](LICENSE) covers the new highlighting grammar and the two samples in this directory only. The rest of the Metal repository is outside its scope.
