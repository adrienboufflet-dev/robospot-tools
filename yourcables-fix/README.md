# Your Cables — fix for the blocked "Ajouter une fixture" dialog

## Problem

The saved page (`yourcables-fixed.html` replaces the previous save) was captured while the
**Ajouter une fixture** dialog was open. The serialized DOM contained:

- the dialog wrapper with inline `display: block` (positioned at `top: 5717.4px`, off-screen),
- the full-screen modal overlay `<div class="ui-widget-overlay ui-front" style="z-index: 100;">`,
  which blocks the whole page on load,
- 4,690 orphaned jQuery UI autocomplete dropdowns and ~290 aria-live spans.

On reload, the overlay is in the HTML before any JavaScript runs, so the page is stuck
immediately. The saved dialog's Close button is dead (event handlers do not survive a save;
`add-fixture.js` re-initializes a fresh hidden dialog, orphaning the saved one).

## What was cleaned

- Removed the **open** dialog instance (`display: block` at `top: 5717.4px`); kept the normal
  **hidden** instance (`display: none`) so `add-fixture.js` still binds correctly.
- Removed the blocking `ui-widget-overlay`.
- Removed all orphaned autocomplete `<ul>` / aria-live `<span>` elements.
- Removed the `value="[object Object]"` serialization artifacts.

Result: 2.88 MB → 1.21 MB, div tags balanced, page parses cleanly.

## Durable fix (apply to the live page)

In the inline `getPageHTML()` function, add to the clone cleanup:

```js
$clone.find(".ui-dialog, .ui-widget-overlay, .ui-autocomplete, .ui-helper-hidden-accessible").remove();
```

And fix the textarea serialization that produces the `[object Object]` artifact:

```js
// before
$(this).attr("value", $(this).text(this.value));
// after
$(this).text(this.value);
```

Note: the `.ui-dialog` removal assumes `add-fixture.js` builds the dialog markup itself
(which the saved DOM suggests). If the dialog markup is static in the source page, keep
`#add-fixture-dialog` while stripping the wrapper instead.
