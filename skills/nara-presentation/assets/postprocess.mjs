// Fix what dom-to-pptx 2.1.3 leaves wrong in every deck:
// table rows are written with h="0" (CSS heights are ignored), and the theme fonts stay Calibri / 맑은 고딕,
// which Google Slides and PowerPoint use for any text typed into a new box.
import path from 'path';
import { pathToFileURL } from 'url';

// rowHeights[slideIndex] = [px, ...] for the one table on that slide, measured in the Noto render
export async function postprocess(buf, { modulesDir, font, rowHeights }) {
  const { default: JSZip } = await import(pathToFileURL(path.join(modulesDir, 'jszip', 'lib', 'index.js')).href);
  const zip = await JSZip.loadAsync(buf);
  const pres = await zip.file('ppt/presentation.xml').async('string');
  const cx = Number(pres.match(/<p:sldSz cx="(\d+)"/)[1]);
  const emu = cx / 1920;
  const fixed = [];

  for (const [i, heights] of Object.entries(rowHeights)) {
    if (!heights.length) continue;
    const part = `ppt/slides/slide${Number(i) + 1}.xml`;
    const xml = await zip.file(part).async('string');
    let k = 0;
    const out = xml.replace(/<a:tr h="0"/g, (m) => (k < heights.length ? `<a:tr h="${Math.round(heights[k++] * emu)}"` : m));
    // a count mismatch means the slide order or table shape is not what we measured: fail loudly, never guess
    if (k !== heights.length || /<a:tr h="0"/.test(out)) throw new Error(`${part}: expected ${heights.length} table rows, found ${k}`);
    zip.file(part, out);
    fixed.push(`${part}: ${k} rows`);
  }

  for (const part of Object.keys(zip.files).filter((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n))) {
    const xml = await zip.file(part).async('string');
    const out = xml.replace(/<a:(majorFont|minorFont)>([\s\S]*?)<\/a:\1>/g, (all, tag, inner) => `<a:${tag}>${inner
      .replace(/<a:latin typeface="[^"]*"/, `<a:latin typeface="${font}"`)
      .replace(/<a:ea typeface="[^"]*"/, `<a:ea typeface="${font}"`)
      .replace(/<a:font script="Hang" typeface="[^"]*"/, `<a:font script="Hang" typeface="${font}"`)}</a:${tag}>`);
    zip.file(part, out);
    fixed.push(`${part}: theme fonts ${font}`);
  }
  return { buf: await zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }), fixed };
}
