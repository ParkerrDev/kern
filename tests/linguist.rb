# Exercise the candidate registration in this process only.
require "digest"
require "json"
require "linguist"

root = File.expand_path("..", __dir__)
editor = File.join(root, "editors/metal-lang")
package = JSON.parse(File.read(File.join(editor, "package.json")))
declaration = package.fetch("contributes").fetch("languages").first
grammar = package.fetch("contributes").fetch("grammars").first
syntax = JSON.parse(File.read(File.join(editor, grammar.fetch("path"))))
name = syntax.fetch("name")
raise "Unexpected language ID" unless grammar.fetch("language") == declaration.fetch("id")
raise "Unexpected grammar scope" unless syntax.fetch("scopeName") == grammar.fetch("scopeName")
raise "Unexpected extension" unless syntax.fetch("fileTypes") == ["metl"] && declaration.fetch("extensions") == [".metl"]

# Follow Linguist's script/update-ids. Leave any future upstream registration intact.
language = Linguist::Language
if language.find_by_extension("file.metl").empty?
  id = Digest::SHA256.hexdigest(name).to_i(16) % (2**30 - 1)
  raise "Language ID in use" if language.find_by_id(id)
  language.create(name: name, type: :programming, color: "#8b99a9", aliases: ["metl"],
                  extensions: [".metl"], tm_scope: syntax.fetch("scopeName"),
                  ace_mode: "text", language_id: id)
end
raise "Wrong language alias" unless language.find_by_alias("metl")&.name == name
{ "metal" => "Metal", "mtl" => "Wavefront Material", "metl" => name }.each do |extension, expected|
  actual = language.find_by_extension("file.#{extension}").map(&:name)
  raise "Unexpected .#{extension} association #{actual}" unless actual == [expected]
end
files = Dir.glob("#{root}/{editors/metal-lang/samples,examples,docs/effects,docs/web,docs/bank}/*.metl")
raise "Missing Metal samples" unless files.size >= 2
files.each do |path|
  blob = Linguist::FileBlob.new(path)
  raise "Unexpected language for #{path}" unless blob.language&.name == name
end
puts "Linguist #{Linguist::VERSION} detected #{files.size} #{name} files with the local registration."
