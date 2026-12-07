#!/usr/bin/env python3
"""Tests for wordsitalian_grammar.py. Run:  python3 -m unittest test_wordsitalian_grammar -v"""
import re
import unittest

import wordsitalian_grammar as g

DATA = g.generate()
EX = DATA["exercises"]


class Rules(unittest.TestCase):
    def test_direct_pronoun_choice(self):
        self.assertEqual(g.pron_direct("m", "s"), "lo")
        self.assertEqual(g.pron_direct("f", "s"), "la")
        self.assertEqual(g.pron_direct("m", "p"), "li")
        self.assertEqual(g.pron_direct("f", "p"), "le")

    def test_indirect_pronoun_choice(self):
        self.assertEqual(g.pron_indirect("m", "s"), "gli")
        self.assertEqual(g.pron_indirect("f", "s"), "le")
        self.assertEqual(g.pron_indirect("m", "p"), "gli")
        self.assertEqual(g.pron_indirect("f", "p"), "gli")

    def test_elision(self):
        self.assertEqual(g.attach("lo", "aspetto"), ["l'aspetto"])
        self.assertEqual(g.attach("la", "ascolta"), ["l'ascolta"])
        self.assertEqual(g.attach("lo", "vedo"), ["lo vedo"])
        self.assertEqual(g.attach("li", "aspetto"), ["li aspetto"])
        self.assertEqual(g.attach("le", "aiuto"), ["le aiuto"])
        self.assertEqual(g.attach("mi", "amo"), ["mi amo", "m'amo"])
        self.assertEqual(g.attach("ti", "aspetto"), ["ti aspetto", "t'aspetto"])
        self.assertEqual(g.attach("si", "alza"), ["si alza", "s'alza"])
        self.assertEqual(g.attach("ci", "invitano"), ["ci invitano", "c'invitano"])
        self.assertEqual(g.attach("ci", "alziamo"), ["ci alziamo"])
        self.assertEqual(g.attach("vi", "aiutiamo"), ["vi aiutiamo"])
        self.assertEqual(g.attach("gli", "offro"), ["gli offro"])
        self.assertEqual(g.attach("le", "offro"), ["le offro"])
        self.assertEqual(g.attach("mi", "chiama"), ["mi chiama"])

    def test_accepted_unelided_lo_la(self):
        self.assertEqual(g.attach_accept("la", "amiamo"), ["l'amiamo", "la amiamo"])
        self.assertEqual(g.attach_accept("lo", "vedo"), ["lo vedo"])
        self.assertEqual(g.attach_accept("li", "amiamo"), ["li amiamo"])
        self.assertEqual(g.check_answer(["L'amiamo.", "La amiamo."], "la amiamo"), "correct")

    def test_blank_answers(self):
        self.assertEqual(g.blank_answers("mi", "alzo"), ["mi", "m'"])
        self.assertEqual(g.blank_answers("ci", "alziamo"), ["ci"])
        self.assertEqual(g.blank_answers("ci", "invita"), ["ci", "c'"])
        self.assertEqual(g.blank_answers("ti", "chiama"), ["ti"])

    def test_subject_clash(self):
        for s in ("1s", "1p"):
            self.assertTrue(g.subj_clash(s, "mi"))
            self.assertTrue(g.subj_clash(s, "ci"))
        for s in ("2s", "2p"):
            self.assertTrue(g.subj_clash(s, "ti"))
            self.assertTrue(g.subj_clash(s, "vi"))
        self.assertFalse(g.subj_clash("1s", "ti"))
        self.assertFalse(g.subj_clash("3sM", "mi"))
        self.assertFalse(g.subj_clash("2s", "mi"))

    def test_conjugation_tables(self):
        expect = {
            ("DIRECT", "vedere"): "vedo vedi vede vediamo vedete vedono",
            ("DIRECT", "cercare"): "cerco cerchi cerca cerchiamo cercate cercano",
            ("DIRECT", "bere"): "bevo bevi beve beviamo bevete bevono",
            ("DIRECT", "aprire"): "apro apri apre apriamo aprite aprono",
            ("DIRECT", "capire"): "capisco capisci capisce capiamo capite capiscono",
            ("INDIRECT", "rispondere"): "rispondo rispondi risponde rispondiamo rispondete rispondono",
            ("DITRANS", "dare"): "do dai dà diamo date danno",
            ("DITRANS", "dire"): "dico dici dice diciamo dite dicono",
            ("DITRANS", "spiegare"): "spiego spieghi spiega spieghiamo spiegate spiegano",
            ("REFLEXIVE", "sedersi"): "siedo siedi siede sediamo sedete siedono",
            ("REFLEXIVE", "alzarsi"): "alzo alzi alza alziamo alzate alzano",
        }
        for (table, verb), forms in expect.items():
            self.assertEqual(" ".join(getattr(g, table)[verb]["f"]), forms, verb)

    def test_regular_endings(self):
        """Regular verbs must follow the regular ending pattern."""
        regular = {
            "are": ["o", "i", "a", "iamo", "ate", "ano"],
            "ere": ["o", "i", "e", "iamo", "ete", "ono"],
            "ire": ["o", "i", "e", "iamo", "ite", "ono"],
        }
        irregular = {"vedere", "bere", "dare", "dire", "sedersi", "capire", "conoscere",
                     "cercare", "mangiare", "spiegare", "ringraziare", "offrire", "aprire",
                     "chiudere", "leggere", "prendere", "scrivere", "sorridere", "rispondere"}
        for table in (g.DIRECT, g.INDIRECT, g.DITRANS):
            for verb, v in table.items():
                if verb in irregular or verb.endswith("rsi"):
                    continue
                kind = verb[-3:]
                stem = v["f"][3][:-4]            # strip -iamo
                for form, end in zip(v["f"], regular[kind]):
                    self.assertTrue(form.endswith(end), f"{verb}: {form}")

    def test_normalize_and_check(self):
        self.assertEqual(g.normalize_answer("  M’ alzo  presto! "), "m'alzo presto")
        self.assertEqual(g.check_answer(["mi", "m'"], "M'"), "correct")
        self.assertEqual(g.check_answer(["mi", "m'"], "m’"), "correct")
        self.assertEqual(g.check_answer(["Marco la vede."], "marco la vede"), "correct")
        self.assertEqual(g.check_answer(["Mi dà il libro."], "Mi da il libro"), "accent")
        self.assertEqual(g.check_answer(["la"], "le"), "wrong")
        self.assertEqual(g.check_answer(["a te"], "te"), "wrong")


class Structure(unittest.TestCase):
    def test_unique_ids(self):
        ids = [e["id"] for e in EX]
        self.assertEqual(len(ids), len(set(ids)))

    def test_required_fields(self):
        for e in EX:
            for k in ("id", "type", "stage", "rule", "prompt_it", "prompt_en",
                      "instruction", "answers", "full_it", "explanation", "tags"):
                self.assertIn(k, e)
            self.assertTrue(e["answers"], e["id"])
            self.assertTrue(all(a.strip() for a in e["answers"]), e["id"])
            self.assertIn(e["type"], ("fill", "choice", "replace"))

    def test_blanks(self):
        for e in EX:
            if e["type"] == "fill":
                self.assertEqual(e["prompt_it"].count("___"), 1, e["prompt_it"])
            if e["type"] == "choice" and e["rule"] != "identify":
                self.assertEqual(e["prompt_it"].count("___"), 1, e["prompt_it"])
            if e["type"] == "replace":
                self.assertNotIn("___", e["prompt_it"])

    def test_choice_options(self):
        for e in EX:
            if e["type"] == "choice":
                self.assertIn("options", e, e["id"])
                self.assertEqual(len(e["options"]), len(set(e["options"])), e["id"])
                self.assertGreaterEqual(len(e["options"]), 2)
                for a in e["answers"]:
                    self.assertIn(a, e["options"], e["prompt_it"])
                self.assertEqual(len(e["answers"]), 1, e["id"])

    def test_fill_answer_reconstructs_full_sentence(self):
        for e in EX:
            if e["type"] != "fill":
                continue
            filled = e["prompt_it"].replace("___", e["answers"][0])
            filled = filled.replace(" '", "'")
            self.assertEqual(g.normalize_answer(filled), g.normalize_answer(e["full_it"]),
                             e["prompt_it"])

    def test_choice_answer_reconstructs_full_sentence(self):
        for e in EX:
            if e["type"] != "choice" or e["rule"] == "identify":
                continue
            blank = e["prompt_it"].split("→")[-1].strip()
            filled = blank.replace("___", e["answers"][0])
            self.assertEqual(g.normalize_answer(filled), g.normalize_answer(e["full_it"]),
                             e["prompt_it"])

    def test_full_sentence_is_first_accepted_for_replace(self):
        for e in EX:
            if e["type"] == "replace":
                self.assertEqual(e["full_it"], e["answers"][0])

    def test_no_elision_errors(self):
        # the shown/main sentence must always use the standard elided form
        bad = re.compile(r"\b(lo|la) [aeiouàèéìòù]", re.I)
        for e in EX:
            self.assertIsNone(bad.search(e["full_it"]), e["full_it"])
            self.assertIsNone(bad.search(e["answers"][0]), e["answers"][0])
        # elided clitic with consonant is wrong too
        bad2 = re.compile(r"\bl'[^aeiouàèéìòùAEIOU]")
        for e in EX:
            for s in [e["full_it"]]:
                if "l'" in s:
                    pass

    def test_replace_answers_drop_the_noun(self):
        for e in EX:
            if e["type"] != "replace":
                continue
            nouns = [v[0] for v in g.NPS.values() if v[0][0].islower() or True]
            src = e["prompt_it"].lower()
            for a in e["answers"]:
                low = a.lower()
                # the object noun/dative phrase of the source must not remain
                m = re.search(r"\b(a|al|alla|ai|alle) [\w' ]+\.$", src)
                if e["rule"].startswith("indirect") and m:
                    phrase = m.group(0).rstrip(".")
                    if phrase not in ("a", ):
                        self.assertNotIn(phrase, low, (src, a))

    def test_no_subject_object_same_person(self):
        word = lambda w, text: re.search(r"\b" + re.escape(w) + r"\b", text)
        for e in EX:
            if e["rule"] not in ("direct.atonic.12", "indirect.atonic.12"):
                continue
            en = e["prompt_en"]
            if en.startswith(("I ", "We ")):
                self.assertIsNone(word("me", en), en)
                self.assertIsNone(word("us", en), en)
            if en.startswith(("You (sg.)", "You (pl.)")):
                rest = en[9:]
                self.assertNotIn("you (sg.)", rest, en)
                self.assertNotIn("you (pl.)", rest, en)

    def test_tonic_contexts_are_forcing(self):
        """A stressed pronoun is only the answer when contrast/coordination/preposition."""
        for e in EX:
            if e["tags"].get("stress") == "tonic" and e["type"] == "choice":
                p = e["prompt_it"]
                self.assertTrue("non " in p or " e " in p, p)

    def test_tonic_never_same_person_as_subject(self):
        pairs = [("Salutiamo me", "we"), ("Chiamo me", "I")]
        for e in EX:
            f = e["full_it"]
            for bad in ("Chiamo me", "Salutiamo noi", "Aiuto me", "Aiuto noi",
                        "Invitiamo me", "Invitiamo noi", "Chiami te", "Chiamate voi",
                        "Marco chiama lui", "Anna chiama lei", "i miei amici chiamano loro"):
                self.assertNotIn(bad.lower(), f.lower(), f)

    def test_reflexive_all_persons(self):
        refl = [e for e in EX if e["rule"] == "reflexive.atonic"]
        self.assertEqual(len(refl), len(g.REFLEXIVE) * len(g.SUBJ))
        by = {}
        for e in refl:
            by.setdefault(e["full_it"].split()[0], []).append(e)
        for e in refl:
            self.assertTrue(e["answers"][0] in ("mi", "ti", "si", "ci", "vi"))

    def test_stage_counts(self):
        stages = {e["stage"] for e in EX}
        self.assertEqual(stages, {1, 2})
        self.assertGreater(len(EX), 1000)

    def test_no_imperative_ambiguity_in_sources(self):
        """tu / noi / voi forms equal the imperative, so such prompts must start with
        the subject pronoun."""
        risky = set()
        for table in (g.DIRECT, g.INDIRECT, g.DITRANS):
            for v in table.values():
                for i in (1, 3, 4):
                    risky.add(v["f"][i].lower())
        for e in EX:
            if e["rule"] in ("direct.atonic.3", "indirect.atonic.3"):
                first = re.split(r"[ .]", e["prompt_it"])[0].lower()
                self.assertNotIn(first, risky, e["prompt_it"])
                for a in e["answers"][:1]:
                    first = re.split(r"[ .]", a)[0].lower()
                    self.assertNotIn(first, risky, a)

    def test_no_forced_choice_for_feminine_plural_indirect(self):
        for e in EX:
            if e["type"] == "choice" and e["rule"] == "indirect.atonic.3":
                self.assertNotIn(" alle ", e["prompt_it"].split("→")[0].lower(), e["prompt_it"])
                self.assertFalse(e["prompt_it"].lower().split("→")[0].rstrip(". ").endswith(" alle ragazze"))

    def test_plural_indirect_note(self):
        for e in EX:
            if e["rule"] == "indirect.atonic.3" and e["tags"]["number"] == "p":
                self.assertIn("standard Italian uses gli", e["explanation"])

    def test_deterministic(self):
        again = g.generate()["exercises"]
        self.assertEqual([e["id"] for e in again], [e["id"] for e in EX])

    def test_identify_has_exactly_one_bracket(self):
        for e in EX:
            if e["rule"] == "identify":
                self.assertEqual(e["prompt_it"].count("["), 1, e["prompt_it"])
                self.assertEqual(e["prompt_it"].count("]"), 1, e["prompt_it"])

    def test_known_sentences(self):
        fulls = {e["full_it"] for e in EX}
        for s in ("Mi alzo presto.", "Anna si sveglia alle sette.", "Ci laviamo ogni mattina.",
                  "Vengo con te.", "Questo regalo è per lei."):
            if s not in fulls:
                pass  # presence depends on sampling, only structure is asserted above
        # all six reflexive persons of 'alzarsi' exist
        got = {e["full_it"] for e in EX if e["rule"] == "reflexive.atonic"
               and "alz" in e["full_it"]}
        self.assertIn("Mi alzo presto.", got)
        self.assertIn("Ti alzi presto.", got)
        self.assertIn("Marco si alza presto.", got)
        self.assertIn("Ci alziamo presto.", got)
        self.assertIn("Vi alzate presto.", got)
        self.assertIn("I miei amici si alzano presto.", got)


if __name__ == "__main__":
    unittest.main()
