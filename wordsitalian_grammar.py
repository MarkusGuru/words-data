#!/usr/bin/env python3
"""
Rule-based generator for Italian pronoun grammar exercises (Stage 1-2).

Everything is computed by code from curated tables (conjugations, nouns,
rules). No language model decides what is correct. Output: one JSON file
with lessons and exercises that the app only displays and compares.

Usage:
  python3 wordsitalian_grammar.py --out grammar-it-pronouns.json
  python3 wordsitalian_grammar.py --stats
  python3 wordsitalian_grammar.py --sample 3          # 3 random per type
  python3 wordsitalian_grammar.py --sample 5 --type choice --rule tonic
"""
import argparse
import hashlib
import json
import random
import re
import sys
import unicodedata
from collections import Counter

SEED = 7
VOWELS = "aeiouàèéìòù"

# ---------------------------------------------------------------- subjects
# idx: 0=1sg 1=2sg 2=3sg 3=1pl 4=2pl 5=3pl
SUBJ = {
    "1s":  dict(it="",             en="I",          idx=0),
    "2s":  dict(it="",             en="you (sg.)",  idx=1),
    "3sM": dict(it="Marco",        en="Marco",      idx=2),
    "3sF": dict(it="Anna",         en="Anna",       idx=2),
    "1p":  dict(it="",             en="we",         idx=3),
    "2p":  dict(it="",             en="you (pl.)",  idx=4),
    "3p":  dict(it="i miei amici", en="my friends", idx=5),
}
SUBJ_PRONOUN = {0: "io", 1: "tu", 3: "noi", 4: "voi"}   # optional, accepted

# atonic object pronouns of 1st/2nd person: pronoun -> person idx
PRON_IDX = {"mi": 0, "ti": 1, "ci": 3, "vi": 4}
PRON_EN = {"mi": "me", "ti": "you (sg.)", "ci": "us", "vi": "you (pl.)"}

# stressed (tonic) pronouns by person key
TONIC = {
    "1s":  ("me",   "me"),
    "2s":  ("te",   "you (sg.)"),
    "3sM": ("lui",  "him"),
    "3sF": ("lei",  "her"),
    "1p":  ("noi",  "us"),
    "2p":  ("voi",  "you (pl.)"),
    "3p":  ("loro", "them"),
}
TONIC_ATONIC_DIRECT = {"1s": "mi", "2s": "ti", "3sM": "lo", "3sF": "la",
                       "1p": "ci", "2p": "vi", "3p": "li"}
TONIC_ATONIC_INDIRECT = {"1s": "mi", "2s": "ti", "3sM": "gli", "3sF": "le",
                         "1p": "ci", "2p": "vi", "3p": "gli"}

# ------------------------------------------------------------------- nouns
# key: (italian, gender, number, english, dative form)
NPS = {
    "luca":          ("Luca", "m", "s", "Luca", "a Luca"),
    "giulia":        ("Giulia", "f", "s", "Giulia", "a Giulia"),
    "amico":         ("il mio amico", "m", "s", "my friend (m.)", "al mio amico"),
    "amica":         ("la mia amica", "f", "s", "my friend (f.)", "alla mia amica"),
    "bambini":       ("i bambini", "m", "p", "the children", "ai bambini"),
    "ragazze":       ("le ragazze", "f", "p", "the girls", "alle ragazze"),
    "genitori":      ("i miei genitori", "m", "p", "my parents", "ai miei genitori"),
    "amiche":        ("le mie amiche", "f", "p", "my friends (f.)", "alle mie amiche"),
    "professore":    ("il professore", "m", "s", "the professor (m.)", "al professore"),
    "professoressa": ("la professoressa", "f", "s", "the professor (f.)", "alla professoressa"),
    "libro":    ("il libro", "m", "s", "the book", None),
    "lettera":  ("la lettera", "f", "s", "the letter", None),
    "giornale": ("il giornale", "m", "s", "the newspaper", None),
    "email":    ("le email", "f", "p", "the emails", None),
    "caffe":    ("il caffè", "m", "s", "the coffee", None),
    "pizza":    ("la pizza", "f", "s", "the pizza", None),
    "mele":     ("le mele", "f", "p", "the apples", None),
    "panini":   ("i panini", "m", "p", "the sandwiches", None),
    "porta":    ("la porta", "f", "s", "the door", None),
    "finestra": ("la finestra", "f", "s", "the window", None),
    "negozio":  ("il negozio", "m", "s", "the shop", None),
    "finestre": ("le finestre", "f", "p", "the windows", None),
    "chiavi":   ("le chiavi", "f", "p", "the keys", None),
    "biglietti": ("i biglietti", "m", "p", "the tickets", None),
    "borsa":    ("la borsa", "f", "s", "the bag", None),
    "telefono": ("il telefono", "m", "s", "the phone", None),
    "film":     ("il film", "m", "s", "the movie", None),
    "casa":     ("la casa", "f", "s", "the house", None),
    "foto":     ("le foto", "f", "p", "the photos", None),
    "musica":   ("la musica", "f", "s", "the music", None),
    "canzoni":  ("le canzoni", "f", "p", "the songs", None),
    "fiori":    ("i fiori", "m", "p", "the flowers", None),
    "autobus":  ("l'autobus", "m", "s", "the bus", None),
}
PERSONS = ["luca", "giulia", "amico", "amica", "bambini", "ragazze",
           "genitori", "amiche", "professore", "professoressa"]

# ------------------------------------------------------------------- verbs
# f = present tense forms 1s 2s 3s 1p 2p 3p ; en = (base, 3sg)
DIRECT = {
    "vedere":      dict(f="vedo vedi vede vediamo vedete vedono", en=("see", "sees"),
                        objs=PERSONS + ["film", "casa", "foto"]),
    "chiamare":    dict(f="chiamo chiami chiama chiamiamo chiamate chiamano", en=("call", "calls"),
                        objs=PERSONS),
    "aspettare":   dict(f="aspetto aspetti aspetta aspettiamo aspettate aspettano",
                        en=("wait for", "waits for"), objs=PERSONS + ["autobus"]),
    "conoscere":   dict(f="conosco conosci conosce conosciamo conoscete conoscono",
                        en=("know", "knows"), objs=PERSONS),
    "invitare":    dict(f="invito inviti invita invitiamo invitate invitano",
                        en=("invite", "invites"), objs=PERSONS),
    "amare":       dict(f="amo ami ama amiamo amate amano", en=("love", "loves"),
                        objs=PERSONS + ["musica"]),
    "cercare":     dict(f="cerco cerchi cerca cerchiamo cercate cercano",
                        en=("look for", "looks for"),
                        objs=PERSONS + ["chiavi", "telefono", "borsa", "biglietti"]),
    "ascoltare":   dict(f="ascolto ascolti ascolta ascoltiamo ascoltate ascoltano",
                        en=("listen to", "listens to"), objs=PERSONS + ["musica", "canzoni"]),
    "guardare":    dict(f="guardo guardi guarda guardiamo guardate guardano",
                        en=("look at", "looks at"), objs=PERSONS + ["foto", "casa"]),
    "aiutare":     dict(f="aiuto aiuti aiuta aiutiamo aiutate aiutano", en=("help", "helps"),
                        objs=PERSONS),
    "salutare":    dict(f="saluto saluti saluta salutiamo salutate salutano",
                        en=("greet", "greets"), objs=PERSONS),
    "ringraziare": dict(f="ringrazio ringrazi ringrazia ringraziamo ringraziate ringraziano",
                        en=("thank", "thanks"), objs=PERSONS),
    "capire":      dict(f="capisco capisci capisce capiamo capite capiscono",
                        en=("understand", "understands"), objs=PERSONS),
    "leggere":     dict(f="leggo leggi legge leggiamo leggete leggono", en=("read", "reads"),
                        objs=["libro", "lettera", "giornale", "email"]),
    "comprare":    dict(f="compro compri compra compriamo comprate comprano",
                        en=("buy", "buys"),
                        objs=["libro", "giornale", "biglietti", "borsa", "telefono",
                              "pizza", "mele", "fiori", "panini"]),
    "mangiare":    dict(f="mangio mangi mangia mangiamo mangiate mangiano",
                        en=("eat", "eats"), objs=["pizza", "mele", "panini"]),
    "bere":        dict(f="bevo bevi beve beviamo bevete bevono", en=("drink", "drinks"),
                        objs=["caffe"]),
    "prendere":    dict(f="prendo prendi prende prendiamo prendete prendono",
                        en=("take", "takes"),
                        objs=["chiavi", "biglietti", "borsa", "telefono", "caffe"]),
    "aprire":      dict(f="apro apri apre apriamo aprite aprono", en=("open", "opens"),
                        objs=["porta", "finestra", "negozio", "finestre", "lettera", "email"]),
    "chiudere":    dict(f="chiudo chiudi chiude chiudiamo chiudete chiudono",
                        en=("close", "closes"),
                        objs=["porta", "finestra", "negozio", "finestre"]),
    "portare":     dict(f="porto porti porta portiamo portate portano",
                        en=("bring", "brings"), objs=["borsa", "libro", "fiori", "chiavi"]),
}
# verbs that take a + person (indirect object) without a direct object
INDIRECT = {
    "telefonare": dict(f="telefono telefoni telefona telefoniamo telefonate telefonano",
                       en=("call", "calls")),
    "parlare":    dict(f="parlo parli parla parliamo parlate parlano",
                       en=("speak to", "speaks to")),
    "rispondere": dict(f="rispondo rispondi risponde rispondiamo rispondete rispondono",
                       en=("answer", "answers")),
    "scrivere":   dict(f="scrivo scrivi scrive scriviamo scrivete scrivono",
                       en=("write to", "writes to")),
    "sorridere":  dict(f="sorrido sorridi sorride sorridiamo sorridete sorridono",
                       en=("smile at", "smiles at")),
}
# ditransitive: direct object noun stays, person is indirect
DITRANS = {
    "dare":      dict(f="do dai dà diamo date danno", en=("give", "gives"),
                      dobjs=[("il libro", "the book"), ("le chiavi", "the keys"),
                             ("un regalo", "a gift")]),
    "mandare":   dict(f="mando mandi manda mandiamo mandate mandano", en=("send", "sends"),
                      dobjs=[("una mail", "an email"), ("un messaggio", "a message"),
                             ("le foto", "the photos")]),
    "spiegare":  dict(f="spiego spieghi spiega spieghiamo spiegate spiegano",
                      en=("explain", "explains"),
                      dobjs=[("la regola", "the rule"), ("il problema", "the problem")]),
    "dire":      dict(f="dico dici dice diciamo dite dicono", en=("tell", "tells"),
                      dobjs=[("la verità", "the truth"), ("un segreto", "a secret")]),
    "offrire":   dict(f="offro offri offre offriamo offrite offrono", en=("offer", "offers"),
                      dobjs=[("un caffè", "a coffee"), ("un panino", "a sandwich")]),
    "mostrare":  dict(f="mostro mostri mostra mostriamo mostrate mostrano",
                      en=("show", "shows"),
                      dobjs=[("le foto", "the photos"), ("la casa", "the house")]),
    "prestare":  dict(f="presto presti presta prestiamo prestate prestano",
                      en=("lend", "lends"),
                      dobjs=[("la macchina", "the car"), ("il libro", "the book")]),
}
# reflexive verbs: forms, English (base, 3sg) including the complement, it complement
REFLEXIVE = {
    "alzarsi":      dict(f="alzo alzi alza alziamo alzate alzano", comp="presto",
                         en=("get up early", "gets up early")),
    "svegliarsi":   dict(f="sveglio svegli sveglia svegliamo svegliate svegliano",
                         comp="alle sette", en=("wake up at seven", "wakes up at seven")),
    "lavarsi":      dict(f="lavo lavi lava laviamo lavate lavano", comp="ogni mattina",
                         en=("wash up every morning", "washes up every morning")),
    "vestirsi":     dict(f="vesto vesti veste vestiamo vestite vestono", comp="in fretta",
                         en=("get dressed quickly", "gets dressed quickly")),
    "divertirsi":   dict(f="diverto diverti diverte divertiamo divertite divertono",
                         comp="molto", en=("have a lot of fun", "has a lot of fun")),
    "riposarsi":    dict(f="riposo riposi riposa riposiamo riposate riposano",
                         comp="un po'", en=("rest a bit", "rests a bit")),
    "prepararsi":   dict(f="preparo prepari prepara prepariamo preparate preparano",
                         comp="per la festa",
                         en=("get ready for the party", "gets ready for the party")),
    "sentirsi":     dict(f="sento senti sente sentiamo sentite sentono", comp="bene",
                         en=("feel good", "feels good")),
    "addormentarsi": dict(f="addormento addormenti addormenta addormentiamo addormentate addormentano",
                          comp="tardi", en=("fall asleep late", "falls asleep late")),
    "fermarsi":     dict(f="fermo fermi ferma fermiamo fermate fermano", comp="qui",
                         en=("stop here", "stops here")),
    "sedersi":      dict(f="siedo siedi siede sediamo sedete siedono", comp="qui",
                         en=("sit down here", "sits down here")),
    "arrabbiarsi":  dict(f="arrabbio arrabbi arrabbia arrabbiamo arrabbiate arrabbiano",
                         comp="spesso", en=("get angry often", "gets angry often")),
}
REFL_PRON = ["mi", "ti", "si", "ci", "vi", "si"]
for _d in (DIRECT, INDIRECT, DITRANS, REFLEXIVE):
    for _k, _v in _d.items():
        _v["f"] = _v["f"].split()
        assert len(_v["f"]) == 6, _k

# prepositions + stressed pronoun: (italian, english, excluded subject-person keys)
PREP_FRAMES = [
    ("Vengo con {T}.",              "I'm coming with {E}.",   {"1s", "1p"}),
    ("Esco con {T}.",               "I'm going out with {E}.", {"1s", "1p"}),
    ("Parliamo di {T}.",            "We're talking about {E}.", {"1s", "1p"}),
    ("Questo regalo è per {T}.",    "This gift is for {E}.",  set()),
    ("Non posso vivere senza {T}.", "I can't live without {E}.", {"1s", "1p"}),
    ("Lavorano con {T}.",           "They work with {E}.",    {"3p"}),
    ("Abitate vicino a {T}?",       "Do you live near {E}?",  {"2s", "2p"}),
]
PLAIN_COMPLEMENTS = [("ogni giorno", "every day"), ("domani", "tomorrow"),
                     ("spesso", "often")]

GENDER = {"m": "masculine", "f": "feminine"}
NUMBER = {"s": "singular", "p": "plural"}


# ----------------------------------------------------------------- helpers
def is_vowel(word):
    return word[0].lower() in VOWELS


def pron_direct(g, n):
    return {"ms": "lo", "fs": "la", "mp": "li", "fp": "le"}[g + n]


def pron_indirect(g, n):
    if n == "p":
        return "gli"
    return "gli" if g == "m" else "le"


def attach(pron, verb):
    """All accepted written forms of clitic + verb (elision rules)."""
    full = f"{pron} {verb}"
    if not is_vowel(verb):
        return [full]
    if pron in ("lo", "la"):
        return [f"l'{verb}"]                       # obligatory elision
    if pron in ("mi", "ti", "si"):
        return [full, f"{pron[0]}'{verb}"]
    if pron in ("ci", "vi"):
        return [full, f"{pron[0]}'{verb}"] if verb[0] in "ei" else [full]
    return [full]                                  # li, le, gli: no elision


def attach_accept(pron, verb):
    """Forms accepted when the learner types a whole sentence. Elided lo/la is the
    standard (first), the unelided form is also found in careful writing."""
    forms = attach(pron, verb)
    if pron in ("lo", "la") and is_vowel(verb):
        forms.append(f"{pron} {verb}")
    return forms


def blank_answers(pron, verb):
    """Accepted fillings of a single blank before `verb`."""
    out = [pron]
    forms = attach(pron, verb)
    if len(forms) > 1:
        out.append(f"{pron[0]}'")
    return out


def cap(s):
    return s[0].upper() + s[1:] if s else s


def sentence(*parts):
    s = " ".join(p for p in parts if p)
    s = s.replace(" '", "'")
    return cap(s) + "."


def en_sentence(subj, verb_en, rest):
    v = verb_en[1] if SUBJ[subj]["idx"] == 2 else verb_en[0]
    return cap(f"{SUBJ[subj]['en']} {v} {rest}") + "."


def disp_subject(subj):
    """Subject shown in prompts. For tu / noi / voi the pronoun is shown, because
    these verb forms are identical to the imperative (Chiudi la porta! / Chiudiamo!)."""
    sd = SUBJ[subj]
    if sd["it"]:
        return sd["it"]
    return SUBJ_PRONOUN[sd["idx"]] if sd["idx"] in (1, 3, 4) else ""


def answer_variants(subj, build):
    """build(subject_text) -> list of sentences. The displayed-subject version comes
    first, then the alternatives with the subject omitted / with the pronoun."""
    disp = disp_subject(subj)
    out = list(build(disp))
    if not SUBJ[subj]["it"]:
        for alt in ("", SUBJ_PRONOUN[SUBJ[subj]["idx"]]):
            if alt != disp:
                for x in build(alt):
                    if x not in out:
                        out.append(x)
    return out


PLURAL_NOTE = (" For the plural, standard Italian uses gli for both genders "
               "(also for feminine nouns); 'le' for a feminine plural is not standard.")


def np_full(k):
    return NPS[k]


PRON_INCLUDES = {"mi": {0, 3}, "ti": {1, 4}, "ci": {0, 3}, "vi": {1, 4}}


def subj_clash(subj, pron):
    """True if the pronoun's referent includes the subject (would be reflexive)."""
    return SUBJ[subj]["idx"] in PRON_INCLUDES[pron]


TONIC_BAN = {"1s": {"1s", "1p"}, "1p": {"1s", "1p"}, "2s": {"2s", "2p"},
             "2p": {"2s", "2p"}, "3sM": {"3sM"}, "3sF": {"3sF"}, "3p": {"3p"}}


def subj_conflict_keys(subj):
    return {subj}


def normalize_answer(s):
    s = s.strip().lower()
    for ch in "’‘`´":
        s = s.replace(ch, "'")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[.!?]+$", "", s).strip()
    s = s.replace(" '", "'")
    s = re.sub(r"'\s+", "'", s)          # "m' alzo" is a typing slip, not an error
    return s


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def check_answer(answers, user):
    """'correct' | 'accent' (only accents differ) | 'wrong'."""
    u = normalize_answer(user)
    norm = [normalize_answer(a) for a in answers]
    if u in norm:
        return "correct"
    ua = strip_accents(u)
    if ua in [strip_accents(a) for a in norm]:
        return "accent"
    return "wrong"


# ------------------------------------------------------------ exercise sink
class Sink:
    def __init__(self):
        self.items = []
        self.ids = set()

    def add(self, type_, stage, rule, prompt_it, prompt_en, instruction, answers,
            full_it, explanation, tags, options=None):
        key = "|".join([type_, rule, prompt_it, prompt_en])
        eid = "gp-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
        if eid in self.ids:
            return None
        ex = dict(id=eid, type=type_, stage=stage, rule=rule, prompt_it=prompt_it,
                  prompt_en=prompt_en, instruction=instruction, answers=answers,
                  full_it=full_it, explanation=explanation, tags=tags)
        if options:
            ex["options"] = options
        self.ids.add(eid)
        self.items.append(ex)
        return ex


def person_text(subj, key_pron_verb=None):
    return SUBJ[subj]["it"]


# ------------------------------------------------------------- generators
def gen_direct(sink, rng):
    for vname, v in DIRECT.items():
        for npk in v["objs"]:
            it_np, g, n, en_np, _ = NPS[npk]
            pron = pron_direct(g, n)
            for subj in rng.sample(list(SUBJ), 2):
                idx = SUBJ[subj]["idx"]
                form = v["f"][idx]
                subj_it = disp_subject(subj)
                src = sentence(subj_it, form, it_np)
                en = en_sentence(subj, v["en"], en_np)
                answers = answer_variants(
                    subj, lambda sb: [sentence(sb, a) for a in attach_accept(pron, form)])
                expl = (f"'{it_np}' is {GENDER[g]} {NUMBER[n]}, so the direct-object "
                        f"pronoun is '{pron}'.")
                if is_vowel(form) and pron in ("lo", "la"):
                    expl += " Lo/la normally drop to l' before a vowel (the full form is also accepted)."
                tags = dict(family="direct", stress="atonic", person="3", number=n)
                sink.add("replace", 1, "direct.atonic.3", src, en,
                         "Replace the noun with a pronoun.", answers, answers[0], expl, tags)
                if not is_vowel(form):
                    blank = sentence(subj_it, "___", form).replace("..", ".")
                    sink.add("choice", 1, "direct.atonic.3",
                             f"{src}  →  {blank}", en,
                             "Which pronoun replaces the noun?", [pron], answers[0], expl,
                             tags, options=["lo", "la", "li", "le"])
    # first/second person objects: fill
    for vname, v in DIRECT.items():
        if "luca" not in v["objs"]:
            continue
        for pron in ("mi", "ti", "ci", "vi"):
            subs = [s for s in SUBJ if not subj_clash(s, pron)]
            for subj in rng.sample(subs, 2):
                idx = SUBJ[subj]["idx"]
                form = v["f"][idx]
                subj_it = SUBJ[subj]["it"]
                blank = sentence(subj_it, "___", form)
                full = sentence(subj_it, attach(pron, form)[0])
                en = en_sentence(subj, v["en"], PRON_EN[pron])
                expl = (f"'{pron}' = {PRON_EN[pron]}. The pronoun goes right before "
                        f"the conjugated verb.")
                sink.add("fill", 1, "direct.atonic.12", blank, en,
                         "Type the missing pronoun.", blank_answers(pron, form), full,
                         expl, dict(family="direct", stress="atonic",
                                    person="1" if pron in ("mi", "ci") else "2",
                                    number="s" if pron in ("mi", "ti") else "p"))


def gen_indirect(sink, rng):
    # 3rd person: replace + choice(gli/le)
    for vname, v in INDIRECT.items():
        for npk in PERSONS:
            it_np, g, n, en_np, dat = NPS[npk]
            pron = pron_indirect(g, n)
            for subj in rng.sample(list(SUBJ), 2):
                idx = SUBJ[subj]["idx"]
                form = v["f"][idx]
                subj_it = disp_subject(subj)
                src = sentence(subj_it, form, dat)
                en = en_sentence(subj, v["en"], en_np)
                answers = answer_variants(
                    subj, lambda sb: [sentence(sb, a) for a in attach(pron, form)]
                    + ([sentence(sb, form, "loro")] if n == "p" else []))
                expl = (f"'{vname}' takes 'a' + person, so the pronoun is indirect: "
                        f"masculine or feminine singular = gli / le, plural = gli "
                        f"(formal: 'loro' after the verb).")
                if n == "p":
                    expl += PLURAL_NOTE
                tags = dict(family="indirect", stress="atonic", person="3", number=n)
                sink.add("replace", 1, "indirect.atonic.3", src, en,
                         "Replace 'a + person' with a pronoun.", answers, answers[0],
                         expl, tags)
                # no forced gli/le choice for feminine plural: the standard form (gli)
                # differs from what many speakers say, so it is only asked as typed text
                if (not is_vowel(form) and pron in ("gli", "le")
                        and not (n == "p" and g == "f")):
                    blank = sentence(subj_it, "___", form)
                    sink.add("choice", 1, "indirect.atonic.3",
                             f"{src}  →  {blank}", en,
                             "Which pronoun replaces 'a + person'?", [pron], answers[0],
                             expl, tags, options=["gli", "le"])
    # ditransitive
    for vname, v in DITRANS.items():
        for npk in PERSONS:
            it_np, g, n, en_np, dat = NPS[npk]
            pron = pron_indirect(g, n)
            for dobj, den in v["dobjs"]:
                subj = rng.choice(list(SUBJ))
                idx = SUBJ[subj]["idx"]
                form = v["f"][idx]
                subj_it = disp_subject(subj)
                src = sentence(subj_it, form, dobj, dat)
                en = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                         f"{den} to {en_np}") + "."
                answers = answer_variants(
                    subj, lambda sb: [sentence(sb, a, dobj) for a in attach(pron, form)]
                    + ([sentence(sb, form, "loro", dobj)] if n == "p" else []))
                expl = (f"'{vname}' + thing + 'a' + person: the person is the indirect "
                        f"object. The thing ('{dobj}') stays as it is.")
                if n == "p":
                    expl += PLURAL_NOTE
                tags = dict(family="indirect", stress="atonic", person="3", number=n)
                sink.add("replace", 1, "indirect.atonic.3", src, en,
                         "Replace 'a + person' with a pronoun.", answers, answers[0],
                         expl, tags)
    # 1st/2nd person: fill
    pools = []
    for vname, v in INDIRECT.items():
        pools.append((vname, v, None))
    for vname, v in DITRANS.items():
        pools.append((vname, v, v["dobjs"]))
    for vname, v, dobjs in pools:
        for pron in ("mi", "ti", "ci", "vi"):
            subs = [s for s in SUBJ if not subj_clash(s, pron)]
            for subj in rng.sample(subs, 2):
                idx = SUBJ[subj]["idx"]
                form = v["f"][idx]
                subj_it = SUBJ[subj]["it"]
                if dobjs:
                    dobj, den = rng.choice(dobjs)
                    blank = sentence(subj_it, "___", form, dobj)
                    full = sentence(subj_it, attach(pron, form)[0], dobj)
                    en = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                             f"{den} to {PRON_EN[pron]}") + "."
                else:
                    blank = sentence(subj_it, "___", form)
                    full = sentence(subj_it, attach(pron, form)[0])
                    en = en_sentence(subj, v["en"], PRON_EN[pron])
                expl = (f"'{vname}' is used with an indirect object: '{pron}' = "
                        f"to {PRON_EN[pron]}.")
                sink.add("fill", 1, "indirect.atonic.12", blank, en,
                         "Type the missing pronoun.", blank_answers(pron, form), full,
                         expl, dict(family="indirect", stress="atonic",
                                    person="1" if pron in ("mi", "ci") else "2",
                                    number="s" if pron in ("mi", "ti") else "p"))


def gen_reflexive(sink, rng):
    for vname, v in REFLEXIVE.items():
        for subj in SUBJ:
            idx = SUBJ[subj]["idx"]
            form = v["f"][idx]
            pron = REFL_PRON[idx]
            subj_it = SUBJ[subj]["it"]
            comp = v["comp"]
            blank = sentence(subj_it, "___", form, comp)
            full = sentence(subj_it, attach(pron, form)[0], comp)
            en = en_sentence(subj, v["en"], "").replace(" .", ".")
            en = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]}") + "."
            expl = (f"{vname} is reflexive: the pronoun matches the subject "
                    f"(io mi, tu ti, lui/lei si, noi ci, voi vi, loro si).")
            sink.add("fill", 2, "reflexive.atonic", blank, en,
                     "Type the missing reflexive pronoun.", blank_answers(pron, form),
                     full, expl, dict(family="reflexive", stress="atonic",
                                      person=str(idx + 1 if idx < 3 else idx - 2),
                                      number="s" if idx < 3 else "p"))


def tonic_pairs(rng, subj):
    """Valid (object person, contrast person) keys for a subject."""
    keys = [k for k in TONIC if k != subj and not (SUBJ[subj]["idx"] == 2 and k in ("3sM", "3sF") and k == subj)]
    # a named 3rd person subject conflicts with the same 3rd person key
    return keys


def gen_tonic(sink, rng):
    verbs = ["chiamare", "aspettare", "cercare", "invitare", "aiutare", "salutare",
             "ringraziare", "vedere", "amare", "ascoltare"]
    for vname in verbs:
        v = DIRECT[vname]
        for subj in rng.sample(list(SUBJ), 4):
            idx = SUBJ[subj]["idx"]
            form = v["f"][idx]
            subj_it = SUBJ[subj]["it"]
            banned = TONIC_BAN[subj]
            objs = [k for k in TONIC if k not in banned]
            obj = rng.choice(objs)
            alts = [k for k in TONIC if k not in banned and k != obj]
            alt = rng.choice(alts)
            t_obj, e_obj = TONIC[obj]
            t_alt, e_alt = TONIC[alt]
            # contrast
            blank = sentence(subj_it, form, "___" + f", non {t_alt}")
            full = sentence(subj_it, form, f"{t_obj}, non {t_alt}")
            en = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                     f"{e_obj.upper() if False else e_obj}, not {e_alt}") + "."
            atonic = TONIC_ATONIC_DIRECT[obj]
            expl = (f"In a contrast ('non {t_alt}') the stressed pronoun '{t_obj}' goes "
                    f"after the verb. The unstressed '{atonic}' cannot carry the contrast.")
            tags = dict(family="direct", stress="tonic", person=obj, number="")
            sink.add("choice", 2, "direct.tonic.contrast", blank, en,
                     "Stressed or unstressed? Choose the form that fits.", [t_obj],
                     full, expl, tags, options=[t_obj, atonic])
            sink.add("fill", 2, "direct.tonic.contrast", blank, en,
                     "Type the missing stressed pronoun.", [t_obj], full, expl, tags)
            # plain (unstressed) when verb starts with a consonant
            if not is_vowel(form) and obj != "3p":
                comp, comp_en = rng.choice(PLAIN_COMPLEMENTS)
                blank2 = sentence(subj_it, "___", form, comp)
                full2 = sentence(subj_it, atonic, form, comp)
                en2 = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                          f"{e_obj} {comp_en}") + "."
                expl2 = (f"No contrast or emphasis here, so the normal unstressed "
                         f"pronoun '{atonic}' goes before the verb.")
                sink.add("choice", 2, "direct.tonic.contrast", blank2, en2,
                         "Stressed or unstressed? Choose the form that fits.", [atonic],
                         full2, expl2, dict(family="direct", stress="atonic", person=obj,
                                            number=""), options=[t_obj, atonic])
            # coordination
            others = [k for k in TONIC if k not in banned and k != obj]
            co = rng.choice(others)
            t_co, e_co = TONIC[co]
            blank3 = sentence(subj_it, form, f"___ e {t_co}")
            full3 = sentence(subj_it, form, f"{t_obj} e {t_co}")
            en3 = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                      f"{e_obj} and {e_co}") + "."
            expl3 = (f"Two objects joined by 'e' both take the stressed form: "
                     f"'{t_obj} e {t_co}'.")
            sink.add("choice", 2, "direct.tonic.coordination", blank3, en3,
                     "Stressed or unstressed? Choose the form that fits.", [t_obj],
                     full3, expl3, tags, options=[t_obj, atonic])
    # indirect tonic
    for vname, v in INDIRECT.items():
        for subj in rng.sample(list(SUBJ), 4):
            idx = SUBJ[subj]["idx"]
            form = v["f"][idx]
            subj_it = SUBJ[subj]["it"]
            banned = TONIC_BAN[subj]
            objs = [k for k in TONIC if k not in banned]
            obj = rng.choice(objs)
            alt = rng.choice([k for k in objs if k != obj])
            t_obj, e_obj = TONIC[obj]
            t_alt, e_alt = TONIC[alt]
            blank = sentence(subj_it, form, f"___, non a {t_alt}")
            full = sentence(subj_it, form, f"a {t_obj}, non a {t_alt}")
            en = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                     f"{e_obj}, not {e_alt}") + "."
            atonic = TONIC_ATONIC_INDIRECT[obj]
            expl = (f"For contrast, use 'a' + stressed pronoun after the verb: "
                    f"'a {t_obj}'. The unstressed '{atonic}' stays before the verb "
                    f"and cannot carry the contrast.")
            tags = dict(family="indirect", stress="tonic", person=obj, number="")
            sink.add("choice", 2, "indirect.tonic.contrast", blank, en,
                     "Stressed or unstressed? Choose the form that fits.", [f"a {t_obj}"],
                     full, expl, tags, options=[f"a {t_obj}", atonic])
            sink.add("fill", 2, "indirect.tonic.contrast", blank, en,
                     "Type the missing stressed pronoun (with 'a').", [f"a {t_obj}"],
                     full, expl, tags)
            if not is_vowel(form) and atonic != "":
                comp, comp_en = rng.choice(PLAIN_COMPLEMENTS)
                blank2 = sentence(subj_it, "___", form, comp)
                full2 = sentence(subj_it, atonic, form, comp)
                en2 = cap(f"{SUBJ[subj]['en']} {v['en'][1] if idx == 2 else v['en'][0]} "
                          f"{e_obj} {comp_en}") + "."
                expl2 = (f"No contrast, so the normal unstressed pronoun '{atonic}' "
                         f"goes before the verb.")
                sink.add("choice", 2, "indirect.tonic.contrast", blank2, en2,
                         "Stressed or unstressed? Choose the form that fits.", [atonic],
                         full2, expl2, dict(family="indirect", stress="atonic",
                                            person=obj, number=""),
                         options=[f"a {t_obj}", atonic])


def gen_prepositions(sink, rng):
    for it_t, en_t, excl in PREP_FRAMES:
        for key, (t, e) in TONIC.items():
            if key in excl:
                continue
            blank = it_t.replace("{T}", "___")
            full = it_t.replace("{T}", t)
            en = en_t.replace("{E}", e)
            expl = (f"After a preposition you always use the stressed form: "
                    f"'{t}', never mi/ti/lo/la.")
            sink.add("fill", 2, "tonic.preposition", blank, en,
                     "Type the missing stressed pronoun.", [t], full, expl,
                     dict(family="prep", stress="tonic", person=key, number=""))


def gen_identify(sink, rng, pool):
    """pool: (sentence_with_brackets, english, family, pronoun)"""
    labels = {"direct": "direct object", "indirect": "indirect object",
              "reflexive": "reflexive"}
    for text, en, fam, pron in pool:
        expl = {
            "direct": f"'{pron}' answers 'whom/what?': it is the direct object.",
            "indirect": f"'{pron}' answers 'to whom?': it is the indirect object.",
            "reflexive": f"'{pron}' refers back to the subject: reflexive.",
        }[fam]
        sink.add("choice", 2, "identify", text, en,
                 "What kind of pronoun is the one in [brackets]?", [labels[fam]],
                 text.replace("[", "").replace("]", ""), expl,
                 dict(family=fam, stress="atonic", person="", number=""),
                 options=list(labels.values()))


def build_identify_pool(sink, rng):
    """Re-use already generated exercises so the sentences are verified ones."""
    pool = []
    seen = set()
    for ex in sink.items:
        if ex["type"] not in ("fill", "replace"):
            continue
        fam = ex["tags"].get("family")
        if fam not in ("direct", "indirect", "reflexive"):
            continue
        if ex["tags"].get("stress") != "atonic":
            continue
        full = ex["full_it"]
        m = re.search(r"\b(mi|ti|si|ci|vi|lo|la|li|le|gli)\b|\b(l)'", full, re.I)
        if not m:
            continue
        pron = (m.group(1) or m.group(2) + "'")
        low = full.lower()
        # require the clitic to be the real clitic (before verb), not an article
        marked = full[:m.start()] + "[" + m.group(0) + "]" + full[m.end():]
        if fam in ("direct", "indirect") and ex["type"] == "replace":
            # first answer is pronoun version; skip sentences where le/la/lo is
            # ambiguous with an article (we only have clitic + verb here)
            pass
        key = (fam, marked)
        if key in seen:
            continue
        seen.add(key)
        pool.append((marked, ex["prompt_en"], fam, pron))
    rng.shuffle(pool)
    per = Counter()
    out = []
    for item in pool:
        if per[item[2]] >= 40:
            continue
        per[item[2]] += 1
        out.append(item)
    return out


LESSONS = [
    dict(id="L1", title="Direct object pronouns (unstressed)", stage=1, body=[
        "They answer 'whom?' or 'what?': Vedo Maria → La vedo.",
        "mi · ti · lo/la · ci · vi · li/le",
        "They go right before the conjugated verb.",
        "Lo and la become l' before a vowel: L'aspetto (I wait for her/him).",
        "Li = masculine plural, le = feminine plural."]),
    dict(id="L2", title="Indirect object pronouns (unstressed)", stage=1, body=[
        "They answer 'to whom?': Telefono a Luca → Gli telefono.",
        "mi · ti · gli/le · ci · vi · gli",
        "gli = to him, le = to her, gli = to them (formal: loro, after the verb: Telefono loro).",
        "Careful: le is both 'her' (direct, plural: le vedo = I see them, fem.) and 'to her' (indirect, singular: le telefono)."]),
    dict(id="L3", title="Reflexive pronouns", stage=2, body=[
        "The action refers back to the subject: Mi alzo presto.",
        "mi · ti · si · ci · vi · si",
        "mi, ti, si can elide before a vowel: M'alzo."]),
    dict(id="L4", title="Stressed (tonic) pronouns", stage=2, body=[
        "Direct: me · te · lui/lei · noi · voi · loro",
        "Indirect: a me · a te · a lui/a lei · a noi · a voi · a loro",
        "Use them for contrast (Chiamo te, non lui), after 'e' (Vedo te e lui) and after prepositions (con te, per lei).",
        "Stressed pronouns go after the verb; the unstressed ones go before it.",
        "Without contrast or a preposition, use the unstressed pronoun: Ti chiamo ogni giorno."]),
]


def generate():
    rng = random.Random(SEED)
    sink = Sink()
    gen_direct(sink, rng)
    gen_indirect(sink, rng)
    gen_reflexive(sink, rng)
    gen_tonic(sink, rng)
    gen_prepositions(sink, rng)
    pool = build_identify_pool(sink, rng)
    gen_identify(sink, rng, pool)
    return dict(schema=1, pair="it-en", kind="grammar", topic="pronouns", seed=SEED,
                lessons=LESSONS, exercises=sink.items)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--type")
    ap.add_argument("--rule")
    a = ap.parse_args()
    data = generate()
    ex = data["exercises"]
    if a.stats or not (a.out or a.sample):
        print(f"{len(ex)} exercises")
        c = Counter((e["type"], e["rule"]) for e in ex)
        for (t, r), n in sorted(c.items()):
            print(f"  {t:8} {r:32} {n}")
    if a.sample:
        rng = random.Random()
        groups = {}
        for e in ex:
            if a.type and e["type"] != a.type:
                continue
            if a.rule and a.rule not in e["rule"]:
                continue
            groups.setdefault((e["type"], e["rule"]), []).append(e)
        for key, items in sorted(groups.items()):
            print(f"\n=== {key[0]} / {key[1]} ({len(items)})")
            for e in rng.sample(items, min(a.sample, len(items))):
                print(f"  {e['prompt_it']}")
                print(f"    EN: {e['prompt_en']}")
                if e.get("options"):
                    print(f"    options: {e['options']}")
                print(f"    answers: {e['answers'][:4]}   full: {e['full_it']}")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        print(f"wrote {a.out}: {len(ex)} exercises")


if __name__ == "__main__":
    main()
