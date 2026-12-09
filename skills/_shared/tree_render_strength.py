"""The strength screen on a tree page: one section, laid out from ``strength_screen``.

Pure, like ``tree_render``: every string is untrusted and goes through
``_html``. What is shown and how it is worded comes from ``strength_screen``;
this module only gives it markup. The script shows, hides and gathers what the
page already holds, and its words are the page's data attributes (ADR-0081 6).
"""

from __future__ import annotations

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared._html import Html, el, join
from skills._shared.delegated_words import first_said
from skills._shared.design_note import note_anchor
from skills._shared.strength_screen import (
    BELOW_ONLY,
    AnalysisShown,
    BelowOnly,
    ChangedBelow,
    ConfirmedScreen,
    SentenceShown,
    SetAsidePlace,
    StrengthScreen,
)
from skills._shared.strength_words import (
    ASK_STRENGTH,
    BELOW_CHANGE_WORDS,
    BELOW_NOTE,
    CHOICES_MEAN,
    CONFIRMED_HEAD,
    GATHER_BUTTON,
    GATHERED_DONE,
    GATHERED_DONE_REVIEW,
    GATHERED_LABEL,
    GATHERED_NEXT,
    GATHERED_REVIEW,
    GATHERED_SENTENCE,
    GATHERED_SET_ASIDE,
    GATHERED_VIEW,
    JOINED_HEAD,
    KEPT_MARK,
    KEPT_NOTE,
    LAID_OUT,
    NEED_NEXT_WHY,
    NEED_ONE,
    NEED_STRENGTH,
    NEED_WHY,
    NEXT_LABEL,
    NEXT_NOTE,
    NEXT_WHY_CLOSE,
    NEXT_WHY_LABEL,
    NEXT_WHY_OPEN,
    NOT_DECIDED,
    NOT_YET_HEAD,
    ONCE_CHOSEN,
    QUESTION_SET_ASIDE,
    QUESTIONS_HEAD,
    REMOVE,
    REVIEW_FIRST,
    REVIEW_NOTE,
    REVIEW_WHAT,
    REVIEW_WHY,
    SET_ASIDE_WHY,
    SPOKEN_ANSWER_HEAD,
    SPOKEN_HEAD,
    UNDO_NOTE,
    VIEW_LABEL,
    VIEW_NOTE,
    WRITTEN_HEAD,
    against_note,
    below_only_line,
    below_only_summary,
    below_summary,
    capped_line,
    change_line,
    confirmed_lead,
    figure_line,
    gathered_head,
    heading,
    how_to_find_out_line,
    kept_summary,
    lead,
    left_out_line,
    next_option_line,
    next_option_value,
    not_used_line,
    not_yet_line,
    note_link,
    once_pasted,
    other_metrics_line,
    proposed_line,
    question_unpicked,
    raised_line,
    records_summary,
    removed_line,
    result_line,
    set_aside_above,
    set_aside_button,
    set_aside_note,
    shown_before_line,
    source_line,
    spoken_answer_lead,
    spoken_unpicked,
    verdict_line,
)
from skills._shared.tree_render_parts import statement_item
from skills._shared.tree_words import CHOICE_WORDS

STRENGTH_CSS = """.strength {
  border: 2px solid var(--accent); padding: .2rem 1rem .6rem; margin: 1rem 0;
  overflow-wrap: anywhere;
}
.strength h2 { margin-top: .6rem; }
.strength .item { border-top: 1px solid var(--line); padding-top: .7rem; margin-top: .7rem; }
.strength button, .strength textarea { font: inherit; }
.strength button { padding: .3rem .8rem; margin: .2rem .3rem .2rem 0; }
.strength button[aria-pressed="true"] { font-weight: 700; outline: 2px solid currentColor; }
.strength button:disabled { opacity: .5; }
.strength textarea { width: 100%; box-sizing: border-box; min-height: 3.5em; }
.strength select { width: 100%; max-width: 100%; box-sizing: border-box; font: inherit; }
.strength .after, .strength .box { background: var(--bg); padding: .4rem .6rem; margin: .4rem 0; }
.strength ul { margin: .2rem 0; padding-left: 1.1rem; }
.strength blockquote { margin: .2rem 0; padding-left: .6rem; border-left: 3px solid var(--line); }
"""

# A sentence is left out while the box of an analysis it rests on is open. The
# gathered text is built from the page's own words and stays on the page.
STRENGTH_SCRIPT = """(function () {
  var root = document.getElementById("strength");
  if (!root) { return; }
  var out = document.getElementById("strength-gathered");
  var message = document.getElementById("strength-message");
  var items = [].slice.call(root.querySelectorAll("[data-sentence]"));
  var boxes = [].slice.call(root.querySelectorAll("[data-aside-box]"));
  var kept = [].slice.call(root.querySelectorAll("input[data-remove]"));
  var chosen = {}, reviews = {};
  function reviewed() {
    return Object.keys(reviews).filter(function (d) { return reviews[d]; });
  }
  function oneLine(text) { return text.replace(/\\s+/g, " ").trim(); }
  function box(design) {
    return boxes.filter(function (b) { return b.dataset.asideBox === design; })[0];
  }
  function setAside(item) {
    return item.dataset.designs.split(" ").some(function (design) {
      var b = box(design);
      return b && !b.hidden;
    });
  }
  function show() {
    var held = reviewed().length > 0;
    root.querySelectorAll("button[data-review]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(!!reviews[b.dataset.review]));
    });
    root.querySelectorAll("[data-review-note]").forEach(function (p) {
      p.hidden = !reviews[p.dataset.reviewNote];
    });
    root.querySelectorAll("button[data-set-aside]").forEach(function (b) {
      b.disabled = held;
    });
    kept.forEach(function (k) {
      k.disabled = held;
      root.querySelectorAll('[data-kept-line="' + k.dataset.kept + '"]').forEach(
        function (p) { p.hidden = !held && k.checked; });
    });
    items.forEach(function (item) {
      var off = held || setAside(item);
      var pick = off ? null : chosen[item.dataset.sentence];
      item.querySelectorAll("button[data-choice]").forEach(function (b) {
        b.setAttribute("aria-pressed", String(b.dataset.choice === pick));
        b.disabled = off || b.hasAttribute("data-unheld");
      });
      item.querySelector("[data-undo]").hidden = !pick;
      item.querySelectorAll("[data-after]").forEach(function (p) {
        p.hidden = off || p.dataset.after !== pick;
      });
      item.querySelectorAll("[data-written]").forEach(function (p) {
        p.hidden = off || p.dataset.written !== pick;
      });
      item.querySelector("[data-set-aside-note]").hidden = held || !setAside(item);
      var n = item.dataset.sentence;
      root.querySelectorAll('[data-for="' + n + '"]').forEach(function (p) {
        p.hidden = off || p.dataset.when !== pick;
      });
      // A sentence raised for another look stays as it is until a strength is chosen.
      var stays = !pick && item.hasAttribute("data-optional");
      root.querySelectorAll('[data-unpicked="' + n + '"]').forEach(function (p) {
        p.hidden = off || !!pick || (stays && !!p.closest("#strength-spoken-answer"));
      });
      root.querySelectorAll('[data-aside-for="' + n + '"]').forEach(function (p) {
        var kept = stays && !!p.closest("#strength-spoken-answer");
        p.hidden = held || !(setAside(item) || kept);
      });
    });
    out.hidden = true;
  }
  root.addEventListener("change", function (event) {
    if (event.target.matches("input[data-remove]")) { show(); }
  });
  root.addEventListener("click", function (event) {
    var b = event.target.closest("button");
    if (!b) { return; }
    if (b.dataset.choice) {
      var n = b.closest("[data-sentence]").dataset.sentence;
      chosen[n] = chosen[n] === b.dataset.choice ? null : b.dataset.choice;
      show();
    } else if (b.dataset.review) {
      reviews[b.dataset.review] = !reviews[b.dataset.review];
      show();
    } else if (b.dataset.setAside) {
      var target = box(b.dataset.setAside);
      target.hidden = !target.hidden;
      b.setAttribute("aria-pressed", String(!target.hidden));
      show();
    } else if (b.id === "strength-gather") {
      gather();
    }
  });
  function gather() {
    var words = out.dataset, lines = [words.head], missing = [];
    var asked = reviewed();
    if (asked.length) {
      asked.forEach(function (d) { lines.push(d + " " + words.review); });
      return paste(lines, words.doneReview);
    }
    items.forEach(function (item) {
      var n = item.dataset.sentence;
      if (setAside(item)) { return; }
      if (!chosen[n]) {
        if (!item.hasAttribute("data-optional")) {
          missing.push(n + " " + words.needStrength);
        }
        return;
      }
      var pressed = item.querySelector('button[data-choice="' + chosen[n] + '"]');
      lines.push(n + " " + words.ofSentence + ": " + pressed.textContent);
    });
    boxes.forEach(function (b) {
      if (b.hidden) { return; }
      var why = oneLine(b.querySelector("textarea").value);
      if (!why) { missing.push(b.dataset.asideBox + " " + words.needWhy); }
      lines.push(b.dataset.asideBox + " " + words.setAside + ": " + why);
    });
    var removed = kept.filter(function (k) { return k.checked; });
    removed.forEach(function (k) { lines.push(k.dataset.remove); });
    var view = oneLine(document.getElementById("strength-view").value);
    if (view) { lines.push(words.view + ": " + view); }
    var next = document.getElementById("strength-next");
    if (next) {
      var why = oneLine(document.getElementById("strength-next-why").value);
      if (next.value && !why) { missing.push(words.needNextWhy); }
      lines.push(words.next + ": " + (next.value ?
        next.value + words.nextWhyOpen + why + words.nextWhyClose : words.noNext));
    }
    // An answer holds a statement or more: a rewritten one stays or is rewritten.
    var stays = view || removed.length < kept.length || items.some(function (item) {
      return item.hasAttribute("data-rewrites") ||
        (chosen[item.dataset.sentence] && !setAside(item));
    });
    if (removed.length && !stays) { missing.push(words.needOne); }
    if (missing.length) {
      message.textContent = missing.join(words.joiner);
      out.hidden = true;
      return;
    }
    paste(lines, words.done);
  }
  function paste(lines, done) {
    message.textContent = done;
    out.value = lines.join("\\n");
    out.hidden = false;
    out.focus();
    out.select();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(out.value).catch(function () {});
    }
  }
  show();
})();
"""


def _set_aside(analysis: AnalysisShown, here: SetAsidePlace) -> list[Html]:
    """Where the analyst sets the result aside: once for an analysis, where it comes first."""
    if analysis.set_aside_at is None:
        return []
    if analysis.set_aside_at != here:
        return [el("p", set_aside_above(analysis), class_="meta")]
    box = f"strength-aside-{analysis.design_id}"
    return [
        el(
            "p",
            el(
                "button",
                set_aside_button(analysis),
                type="button",
                aria_pressed="false",
                data_set_aside=analysis.design_id,
            ),
        ),
        el(
            "div",
            el("label", SET_ASIDE_WHY, for_=box),
            el("textarea", "", id=box),
            class_="box",
            data_aside_box=analysis.design_id,
            hidden="",
        ),
    ]


def _review(analysis: AnalysisShown) -> Html:
    """Why a review is advised, what it is, and the one place it is asked for."""
    return el(
        "div",
        el("p", REVIEW_WHY, class_="meta"),
        el("p", REVIEW_WHAT, class_="meta"),
        el(
            "button",
            REVIEW_FIRST,
            type="button",
            data_review=analysis.design_id,
            aria_pressed="false",
        ),
        el(
            "p",
            REVIEW_NOTE,
            class_="after",
            data_review_note=analysis.design_id,
            hidden="",
        ),
        class_="box",
    )


def _results(analysis: AnalysisShown) -> list[Html | None]:
    return [
        el("p", not_used_line(analysis, analysis.not_used))
        if analysis.not_used is not None
        else None,
        *(el("p", result_line(analysis, result)) for result in analysis.results),
        el("p", other_metrics_line(analysis), class_="meta")
        if analysis.other_metrics
        else None,
        *(el("p", figure_line(figure), class_="meta") for figure in analysis.figures),
        el(
            "p",
            el("a", note_link(analysis), href=f"#{note_anchor(analysis.design_id)}"),
        ),
        el("p", verdict_line(analysis)) if analysis.verdict_shown else None,
        _review(analysis) if analysis.review_advised else None,
    ]


def _analysis(analysis: AnalysisShown, here: int) -> Html:
    return el(
        "div",
        el(
            "details",
            el("summary", records_summary(analysis)),
            el("ul", join(el("li", record) for record in analysis.records)),
            data_records=analysis.design_id,
        ),
        *_results(analysis),
        *_set_aside(analysis, here),
        data_analysis=analysis.design_id,
    )


def _changed(screen: StrengthScreen, changes: tuple[ChangedBelow, ...]) -> Html:
    return el(
        "ul",
        join(
            statement_item(
                change.statement,
                first_said(change.statement),
                change.note,
                f"（{BELOW_CHANGE_WORDS[change.change]}）",
                *(
                    el("div", left_out_line(why), class_="meta")
                    for why in change.left_out
                ),
            )
            for change in changes
        ),
    )


def _sentence(screen: StrengthScreen, sentence: SentenceShown, *, upload: bool) -> Html:
    buttons = [
        el(
            "button",
            CHOICE_WORDS[choice],
            type="button",
            data_choice=choice.value,
            aria_pressed="false",
            # Nothing to write for it: its confirmation has no verdict.
            data_unheld=None if sentence.can_choose(choice) else "",
            disabled=None if sentence.can_choose(choice) else "",
        )
        for choice in StrengthChoice
    ]
    after = [
        part
        for choice, statements in sentence.variants.items()
        for part in (
            # The line names an expected question when it warns: never uploaded.
            None
            if upload
            else el(
                "p",
                proposed_line(sentence, choice),
                class_="after",
                data_after=choice.value,
                hidden="",
            ),
            el(
                "div",
                el("p", WRITTEN_HEAD, class_="meta"),
                el(
                    "ul",
                    join(
                        statement_item(
                            s,
                            first_said(s),
                            against_note(screen.against, s, subject=True),
                        )
                        for s in statements
                    ),
                ),
                # What is said to the customer sits right beside what goes on record.
                *(
                    ()
                    if upload
                    else (
                        el("p", SPOKEN_HEAD, class_="meta"),
                        el("p", sentence.spoken[choice]),
                    )
                ),
                class_="box",
                data_written=choice.value,
                hidden="",
            ),
        )
    ]
    below = [
        el(
            "details",
            el("summary", below_summary(source)),
            _changed(screen, source.changes),
            el("p", BELOW_NOTE, class_="meta"),
            *(
                part
                for a in source.set_aside
                for part in _set_aside(a, sentence.number)
            ),
            data_below=source.node_id,
        )
        for source in sentence.sources
        if source.changes
    ]
    return el(
        "div",
        # Which question was studied comes first, then the sentence.
        el("p", source_line(sentence), class_="meta"),
        el("p", el("strong", f"{sentence.number}. {sentence.text}")),
        el("p", change_line(sentence), class_="meta"),
        el("p", raised_line(sentence), class_="meta") if sentence.raised else None,
        *(_analysis(a, sentence.number) for a in sentence.analyses),
        *(el("p", capped_line(a), class_="meta") for a in sentence.capped_by()),
        el("p", ASK_STRENGTH, class_="meta"),
        el("div", *buttons),
        el("p", UNDO_NOTE, class_="meta", data_undo="", hidden=""),
        *after,
        el(
            "p",
            set_aside_note(sentence),
            class_="after",
            data_set_aside_note="",
            hidden="",
        ),
        *below,
        class_="item",
        data_sentence=str(sentence.number),
        data_designs=" ".join(a.design_id for a in sentence.analyses),
        # Left unchosen, the statement it would rewrite stays.
        data_optional="" if sentence.raised else None,
        data_rewrites=None if sentence.replaces is None else "",
    )


def _below_only(screen: StrengthScreen, below: BelowOnly) -> Html:
    return el(
        "div",
        el("p", below_only_line(below)),
        _changed(screen, below.changes),
        # 0: an analysis no sentence rests on is set aside here.
        *(part for a in below.set_aside for part in _set_aside(a, BELOW_ONLY)),
    )


def _folded(screen: StrengthScreen) -> Html | None:
    below_only = (
        el(
            "details",
            el("summary", below_only_summary(screen)),
            el("p", BELOW_NOTE, class_="meta"),
            join(_below_only(screen, below) for below in screen.below_only),
            id="strength-below-only",
            # The only thing to read on a screen with no sentence to choose for.
            **({} if screen.sentences else {"open": ""}),
        )
        if screen.below_only
        else None
    )
    kept = (
        el(
            "details",
            el("summary", kept_summary(screen)),
            el("p", f"{KEPT_NOTE}{KEPT_MARK}", class_="meta"),
            el(
                "ul",
                join(
                    statement_item(
                        statement,
                        first_said(statement),
                        el(
                            "div",
                            el(
                                "label",
                                el(
                                    "input",
                                    type="checkbox",
                                    data_remove=removed_line(statement.text),
                                    data_kept=str(at),
                                ),
                                f" {REMOVE}",
                            ),
                        ),
                    )
                    for at, statement in enumerate(screen.kept)
                ),
            ),
            id="strength-kept",
        )
        if screen.kept
        else None
    )
    shown_before = (
        el("p", shown_before_line(screen), class_="meta")
        if screen.shown_before
        else None
    )
    if not (below_only or kept or shown_before):
        return None
    return el("div", below_only, kept, shown_before, class_="item")


def _not_yet(screen: StrengthScreen) -> Html | None:
    if not screen.not_yet:
        return None
    return el(
        "div",
        el("h3", NOT_YET_HEAD),
        el(
            "ul",
            join(
                el(
                    "li",
                    not_yet_line(item),
                    el("div", how_to_find_out_line(item), class_="meta"),
                )
                for item in screen.not_yet
            ),
        ),
        class_="item",
        id="strength-not-yet",
    )


def _waiting(number: int, said: dict[StrengthChoice, str]) -> list[Html]:
    """What each choice of sentence *number* would say here, shown once it is pressed."""
    return [
        el("p", text, data_for=str(number), data_when=choice.value, hidden="")
        for choice, text in said.items()
    ]


def _spoken_answer(screen: StrengthScreen) -> Html | None:
    """The whole answer as spoken: the kept lines and the chosen line of each sentence."""
    if not screen.spoken_answer:
        return None
    spoken = {sentence.number: sentence.spoken for sentence in screen.sentences}
    return el(
        "div",
        el("h3", SPOKEN_ANSWER_HEAD),
        el("p", spoken_answer_lead(screen.subject, on_page=True), class_="meta"),
        el(
            "div",
            *(
                line
                for part in screen.spoken_answer
                for line in (
                    [
                        el(
                            "p",
                            part.text,
                            data_kept_line=None
                            if part.kept is None
                            else str(part.kept),
                        )
                    ]
                    if part.sentence is None
                    else [
                        *_waiting(part.sentence, dict(spoken[part.sentence])),
                        el(
                            "p",
                            spoken_unpicked(part.sentence),
                            class_="meta",
                            data_unpicked=str(part.sentence),
                        ),
                        *(
                            [
                                el(
                                    "p",
                                    part.text,
                                    data_aside_for=str(part.sentence),
                                    hidden="",
                                )
                            ]
                            if part.text
                            else []
                        ),
                    ]
                )
            ),
            class_="box",
        ),
        class_="item",
        id="strength-spoken-answer",
    )


def _questions(screen: StrengthScreen) -> Html | None:
    if not screen.questions:
        return None
    return el(
        "div",
        el("h3", QUESTIONS_HEAD),
        *(
            el(
                "details",
                el("summary", question.question),
                *_waiting(question.bears_on, question.answers),
                el(
                    "p",
                    question_unpicked(question),
                    class_="meta",
                    data_unpicked=str(question.bears_on),
                ),
                el(
                    "p",
                    QUESTION_SET_ASIDE,
                    class_="meta",
                    data_aside_for=str(question.bears_on),
                    hidden="",
                ),
            )
            for question in screen.questions
        ),
        class_="item",
        id="strength-questions",
    )


def _next(screen: StrengthScreen) -> Html | None:
    """The next decision, taken with the strengths; not deciding is the first option."""
    if not screen.next_options:
        return None
    return el(
        "div",
        el("p", el("label", el("strong", NEXT_LABEL), for_="strength-next")),
        el(
            "select",
            el("option", NOT_DECIDED, value=""),
            *(
                el("option", next_option_line(option), value=next_option_value(option))
                for option in screen.next_options
            ),
            id="strength-next",
        ),
        el("p", NEXT_NOTE, class_="meta"),
        el("p", el("label", NEXT_WHY_LABEL, for_="strength-next-why")),
        el("textarea", "", id="strength-next-why"),
        class_="item",
    )


def strength_section(
    screen: StrengthScreen | None, *, upload: bool = False
) -> Html | None:
    """The section of *screen*; none when there is nothing to choose.

    With *upload*, the section of the page that is uploaded: nothing said to
    the customer or asked by them, and no warning that names it (ADR-0081 7).
    """
    if screen is None:
        return None
    return el(
        "section",
        el("h2", heading(screen)),
        el("p", lead(screen)),
        *(
            (el("p", LAID_OUT), el("p", CHOICES_MEAN), el("p", ONCE_CHOSEN))
            if screen.sentences
            else ()
        ),
        join(
            _sentence(screen, sentence, upload=upload) for sentence in screen.sentences
        ),
        _folded(screen),
        *(
            ()
            if upload
            else (_not_yet(screen), _spoken_answer(screen), _questions(screen))
        ),
        el(
            "div",
            el("label", el("strong", VIEW_LABEL), VIEW_NOTE, for_="strength-view"),
            el("textarea", "", id="strength-view"),
            class_="item",
        ),
        _next(screen),
        el(
            "div",
            el("button", GATHER_BUTTON, type="button", id="strength-gather"),
            el("p", once_pasted(screen), id="strength-message", role="status"),
            el(
                "textarea",
                "",
                id="strength-gathered",
                readonly="",
                hidden="",
                rows="8",
                aria_label=GATHERED_LABEL,
                data_head=gathered_head(screen),
                data_of_sentence=GATHERED_SENTENCE,
                data_set_aside=GATHERED_SET_ASIDE,
                data_view=GATHERED_VIEW,
                data_need_strength=NEED_STRENGTH,
                data_need_why=NEED_WHY,
                data_need_one=NEED_ONE,
                data_joiner="、",
                data_done=GATHERED_DONE,
                data_review=GATHERED_REVIEW,
                data_done_review=GATHERED_DONE_REVIEW,
                data_next=GATHERED_NEXT,
                data_next_why_open=NEXT_WHY_OPEN,
                data_next_why_close=NEXT_WHY_CLOSE,
                data_no_next=NOT_DECIDED,
                data_need_next_why=NEED_NEXT_WHY,
            ),
            class_="item",
        ),
        class_="strength now",
        id="strength",
    )


def confirmed_section(confirmed: ConfirmedScreen | None) -> Html | None:
    """What stays on the page once the round is confirmed: how the answer is said.

    Nothing here is pressed, and none of it goes into the page that is
    uploaded: each part is said to the customer, or asked by them (ADR-0081 3, 7).
    """
    if confirmed is None or not confirmed.spoken:
        return None
    return el(
        "section",
        el("h2", CONFIRMED_HEAD),
        el("p", confirmed_lead(confirmed)),
        el(
            "div",
            el("h3", JOINED_HEAD),
            el("p", confirmed.joined),
            class_="item",
        )
        if confirmed.joined
        else None,
        el(
            "div",
            el("h3", SPOKEN_ANSWER_HEAD),
            el(
                "p", spoken_answer_lead(confirmed.subject, on_page=False), class_="meta"
            ),
            el("div", *(el("p", line) for line in confirmed.spoken), class_="box"),
            class_="item",
        ),
        el(
            "div",
            el("h3", NOT_YET_HEAD),
            el(
                "ul",
                join(
                    el(
                        "li",
                        item.text,
                        el("div", how_to_find_out_line(item), class_="meta"),
                    )
                    for item in confirmed.not_yet
                ),
            ),
            class_="item",
        )
        if confirmed.not_yet
        else None,
        el(
            "div",
            el("h3", QUESTIONS_HEAD),
            *(
                el("details", el("summary", question), el("p", answer))
                for question, answer in confirmed.questions
            ),
            class_="item",
        )
        if confirmed.questions
        else None,
        class_="strength",
        id="strength-confirmed",
    )
