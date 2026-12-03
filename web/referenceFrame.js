// The connector and Colab both consume PNG, including previously installed connectors.
const maxBytes = 8 * 1024 * 1024;
export const formats = 'PNG / JPEG / WebP / GIF / BMP';
export const acceptFrames = '.png,.jpg,.jpeg,.webp,.gif,.bmp,image/png,image/jpeg,image/webp,image/gif,image/bmp';

function imageType(bytes) {
  const header = String.fromCharCode(...bytes);
  if (header.startsWith('\x89PNG\r\n\x1a\n')) return 'image/png';
  if (header.startsWith('\xff\xd8\xff')) return 'image/jpeg';
  if (header.startsWith('RIFF') && header.slice(8) === 'WEBP') return 'image/webp';
  if (/^GIF8[79]a/.test(header)) return 'image/gif';
  if (header.startsWith('BM')) return 'image/bmp';
  throw Error('请选择支持的图片格式。');
}

export async function readReferenceFrame(file) {
  if (file.size > maxBytes) throw Error('每张参考帧限 8 MiB');
  const type = imageType(new Uint8Array(await file.slice(0, 12).arrayBuffer()));
  const source = file.slice(0, file.size, type);
  const image = new Image();
  const objectUrl = URL.createObjectURL(source);
  try {
    image.src = objectUrl;
    await image.decode();
    const {naturalWidth: width, naturalHeight: height} = image;
    if (width * height > 24000000) throw Error('参考帧不能超过 2400 万像素。');
    let png = source;
    let resized = false;
    if (type !== 'image/png') {
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      // drawImage uses the default (first) frame for animated images.
      for (;;) {
        canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
        png = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        if (!png) throw Error('读取图片失败，请重新选择。');
        if (png.size <= maxBytes) break;
        const scale = Math.min(0.85, Math.sqrt(maxBytes / png.size));
        canvas.width = Math.max(1, Math.floor(canvas.width * scale));
        canvas.height = Math.max(1, Math.floor(canvas.height * scale));
        resized = true;
      }
    }
    const url = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(png);
    });
    return {frame: {name: file.name, url}, resized};
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}
