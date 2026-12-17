# Dynamic web form selectors

Pattern for web applications that regenerate element identifiers on every page load. Applies to the serialization-independent question "what do I target", not to which Browser/Recorder action serializes it.

## Symptom

The exported DOM shows an `id` and `name` that look like noise and differ between two captures of the same field:

```html
<div ng-reflect-form="[object Object]" class="ng-untouched ng-pristine ng-invalid">
  <label>Last Name</label>
  <input ng-reflect-name="labelLastName" id="4XFUw" name="4XFUw" class="ng-untouched ng-pristine ng-invalid">
</div>
```

Angular, React and similar frameworks commonly produce this. A recorded object or an XPath pinned to `@id` passes on the capture run and fails on every later run. Treat a short random-looking `id` as a warning sign during recording, not as a stable anchor.

## Anchor order

Prefer, in this order:

1. **Visible label text**, when the markup pairs a `<label>` with the control:
   `//label[normalize-space(text())='Last Name']/following-sibling::input`
2. **Framework binding attributes** that come from source code rather than from a generator:
   `//input[@ng-reflect-name='labelLastName']`
   These are stable across loads but can disappear in a production build. Verify in the environment that will actually run, not in a dev build.
3. **Structural position inside a labelled container**, when neither of the above exists:
   `//div[.//label[normalize-space(.)='Address']]//input`
4. `@id` only when the identifier is clearly authored (`#customer-email`), never when it looks generated.

Avoid absolute paths and index-only XPath (`/div[3]/div[2]/input`): they break on any layout change, and they break silently, filling the wrong field instead of failing.

## Matching rules

- Use `normalize-space(text())` rather than `text()`. Source formatting puts newlines and padding inside labels, and `text()='Last Name'` then matches nothing.
- Use `=` on a normalized label when labels on the page share prefixes. `contains(.,'Name')` matches First Name, Last Name and Company Name at once; the bot silently fills one field three times.
- Use `contains(normalize-space(.),'...')` for buttons, where the accessible name carries case and whitespace variation: `//button[contains(normalize-space(.),'Start')]`.
- Check the element type before writing the XPath. A control labelled as a button is often an `<a>`; an `//a[...]` predicate and a `//button[...]` predicate are not interchangeable.
- A union covers both shapes when the markup is not settled: `//input[@type='submit'] | //button[contains(normalize-space(.),'Submit')]`.

## Where the selector belongs

One system module owns every selector for that system. No process bot and no other module carries an XPath for it. Two consequences:

- A UI change is a single-folder change, and the folder README's selector table is the inventory of what to re-verify.
- A module bot that fills a form takes **one record** (a `DICTIONARY` of typed values) and performs one submit. Iteration lives in the caller. That keeps the unit re-runnable for a single failing row instead of forcing a full replay.

## Data typing before typing into the field

Values read from a spreadsheet arrive typed. A phone number read as a number and sent to a text input arrives in scientific notation, and an ID with leading zeros arrives truncated. Convert to `STRING` in the caller, before building the record dictionary, so the UI module receives text only and stays free of format logic.
