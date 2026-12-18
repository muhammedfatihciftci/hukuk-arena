// Optional local Java 8 adapter. No model download and no remote data.
var Reader = Java.type("java.io.BufferedReader");
var Input = Java.type("java.io.InputStreamReader");
var Writer = Java.type("java.io.PrintWriter");
var System = Java.type("java.lang.System");
var Morph = Java.type("zemberek.morphology.TurkishMorphology");
var Spell = Java.type("zemberek.normalization.TurkishSpellChecker");
var checker = new Spell(Morph.createWithDefaults());
var input = new Reader(new Input(System["in"], "UTF-8"));
var output = new Writer(new java.io.OutputStreamWriter(System.out, "UTF-8"), true);
var word;
while ((word = input.readLine()) !== null) {
  output.println("TR142\t" + word + "\t" + (checker.check(word) ? "1" : "0"));
}
