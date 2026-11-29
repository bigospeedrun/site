import katex from 'katex';

/** Render trusted TeX at build time. The shared layout loads the KaTeX stylesheet. */
export const math = (tex: string, displayMode = false) => katex.renderToString(tex, {
  displayMode, throwOnError: true, output: 'htmlAndMathml', trust: false,
});

/** Render display and inline TeX delimiters in authored HTML. */
export const inlineMath = (html: string) => html
  .replace(/\\\[([\s\S]*?)\\\]/g, (_, tex) => math(tex, true))
  .replace(/\\\(([\s\S]*?)\\\)/g, (_, tex) => math(tex));

const escapeText = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/** Render plain text (a reviewed credit note): escape it as text and render its \( \) and \[ \] TeX with KaTeX. */
export const textMath = (text: string) => text
  .split(/(\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\))/)
  .map((part, i) => i % 2 === 0 ? escapeText(part) : math(part.slice(2, -2), part.startsWith('\\[')))
  .join('');
