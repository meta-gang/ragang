# Bundled dashboard font

The dashboard uses the **unmodified Pretendard Variable v1.3.9** WOFF2 font from
[orioncactus/pretendard](https://github.com/orioncactus/pretendard/releases/tag/v1.3.9),
source commit `5c41199ea0024a9e0b2cb31735265056e5472d76`.

- Source: `packages/pretendard/dist/web/variable/woff2/PretendardVariable.woff2`
- License: **SIL Open Font License 1.1**. The complete original copyright and
  license are retained in `Pretendard-LICENSE.txt`; the production build emits
  that file under `licenses/` and links it from the desktop navigation footer.
- Runtime: one local `@font-face` family, `RAGANG Pretendard`, registered at
  weights **400–700** with `font-display: swap` and `format('woff2')`.
- No external font stylesheet, CDN or font request is used at runtime.
- `Pretendard-metadata.json` records the original asset digest and verification:
  **14,336 Unicode cmap entries**, all **11,172 modern Hangul syllables** in
  U+AC00–U+D7A3, and the original variable `wght` axis 45–930. The dashboard only
  requests weights 400–700.

The cmap and axis were inspected with fontTools against the actual WOFF2 file.
The asset test verifies the pinned, inspected binary rather than requiring a
font-analysis dependency for normal dashboard development. When upgrading the
font, obtain the font and license from the same upstream release, inspect the
actual cmap/axis again, and update the metadata and its test together.

The older NotoSans assets remain as pre-existing source files for repository
history. They are no longer imported or emitted by the dashboard build.
