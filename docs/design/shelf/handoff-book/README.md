# The book: mock code for the build

The CSS and JS that drew the approved boards `AuthorPage3`, `BookStates` and `MyBookEdit` by injecting markup into the running app. Use it as a measured reference for sizes, spacing and colours. It is not production code: it is not React, and it overrides the app with `!important`. Later rules in a file win over earlier ones.

- `reader.css`: the plate, the sun, the contents lines, the chapter page and the edge cases.
- `author-spread.js`, `chapter-spread.js`: the markup for both spreads, and the sun's dot field (the `sunrise` function).
- `states.css`: hover, focus, pressed and the tips.
- `editing.css`, `text-box-fit.js`: My book editing, with the field gaps.
- `phone.css`, `phone.js`: the phone pages.

Where this code disagrees with the handoff in `docs/design/system.md` ("Build handoff: the book"), the handoff wins. For example, the sun is drawn here in two colours, and the handoff makes it one.
