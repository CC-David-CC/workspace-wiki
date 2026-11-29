import { encodeBase64 } from './ydoc.js';

/** Raster formats the portable HTML export can embed from project bytes. */
function imageType(bytes) {
  const matches = (signature, offset = 0) => signature.every((value, i) => bytes[offset + i] === value);
  if (matches([137, 80, 78, 71, 13, 10, 26, 10])) return 'image/png';
  if (matches([255, 216, 255])) return 'image/jpeg';
  if (matches([71, 73, 70, 56]) && [55, 57].includes(bytes[4]) && bytes[5] === 97) return 'image/gif';
  if (matches([82, 73, 70, 70]) && matches([87, 69, 66, 80], 8)) return 'image/webp';
  if (matches([102, 116, 121, 112], 4) && (matches([97, 118, 105, 102], 8) || matches([97, 118, 105, 115], 8))) return 'image/avif';
  if (matches([66, 77])) return 'image/bmp';
  return '';
}

export async function embeddedImage(blob) {
  if (!blob) return '';
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const type = imageType(bytes);
  return type ? `data:${type};base64,${encodeBase64(bytes)}` : '';
}
