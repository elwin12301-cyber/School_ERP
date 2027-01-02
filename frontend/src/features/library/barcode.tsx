/** Code 128, set B: read by simple laser scanners as well as by cameras (research R6). */
export const PATTERNS = (
  "212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 " +
  "123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 " +
  "232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 " +
  "313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 " +
  "111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 " +
  "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 " +
  "114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112"
).split(" ");

const START_B = 104;
const STOP = 106;

/** The values of the symbols for a text, with start, check and stop. */
export function symbols(text: string): number[] {
  const data = [...text].map((c) => c.charCodeAt(0) - 32);
  const check = data.reduce((sum, value, i) => sum + value * (i + 1), START_B) % 103;
  return [START_B, ...data, check, STOP];
}

export function Barcode({ text }: { text: string }) {
  const widths = symbols(text).flatMap((v) => [...(PATTERNS[v] ?? "")].map(Number));
  // Bars and spaces take turns; each starts where those before it end, after a quiet zone.
  const starts = widths.map((_, i) => widths.slice(0, i).reduce((a, b) => a + b, 10));
  const x = widths.reduce((a, b) => a + b, 10);
  const bars = widths.map((width, i) => (i % 2 === 0 ? <rect key={i} x={starts[i]} y={0} width={width} height={40} /> : null));
  return (
    <svg viewBox={`0 0 ${x + 10} 40`} width={(x + 10) * 1.4} height={48} role="img" aria-label={text} preserveAspectRatio="none" fill="#000" style={{ background: "#fff" }}>
      {bars}
    </svg>
  );
}
