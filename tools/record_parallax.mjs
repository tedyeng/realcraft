#!/usr/bin/env node
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import process from 'node:process';
import { pathToFileURL } from 'node:url';

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2',
};

const RESOLUTION_PRESETS = {
  '720p': { viewport: { width: 1280, height: 720 }, dpr: 1, outW: 1280, outH: 720, defaultFps: 30, bitrate: '6M', maxrate: '9M' },
  '1080p': { viewport: { width: 1920, height: 1080 }, dpr: 1, outW: 1920, outH: 1080, defaultFps: 60, bitrate: '18M', maxrate: '26M' },
  '4k': { viewport: { width: 1920, height: 1080 }, dpr: 2, outW: 3840, outH: 2160, defaultFps: 60, bitrate: '45M', maxrate: '65M' },
};

const DEFAULT_KEYFRAMES = [
  [0.0, 0.0],
  [3.0, 0.0],
  [4.5, 0.088],
  [6.2, 0.125],
  [8.4, 0.24],
  [11.8, 0.355],
  [14.0, 0.47],
  [17.4, 0.58],
  [19.6, 0.685],
  [22.8, 0.795],
  [25.0, 0.9],
  [27.4, 0.968],
  [29.0, 0.985],
];

function printUsage() {
  console.log(`Usage: node tools/record_parallax.mjs --site <dir> --out <mp4> [options]

Options:
  --site <dir>            Static parallax site directory containing index.html
  --out <file.mp4>        Output MP4 path
  --bgm <audio_file>      Optional BGM audio file (omit for silent stereo track)
  --duration <sec>        Output video duration in seconds (default: 29.0)
  --resolution <preset>   Output preset: 720p | 1080p | 4k (default: 4k)
  --fps <int>             Frame rate (default: 60 for 4k/1080p, 30 for 720p)
  --keyframes <file.json> Optional JSON file with [[t, p], ...] or { keyframes: [...] }
  --bgm-volume <float>    BGM gain multiplier (default: 0.88)
  --fade-in <sec>         Audio fade-in duration (default: 0.5)
  --fade-out <sec>        Audio fade-out duration (default: 1.8)
  --clean-ui              Hide corner header, chapter rail, and finale action buttons (?cinema=1)
  --software              Force libx264 software encoding instead of h264_videotoolbox
  -h, --help              Show this help message`);
}

function parseArgs(argv) {
  const args = {
    resolution: '4k',
    duration: 29.0,
    bgmVolume: 0.88,
    fadeIn: 0.5,
    fadeOut: 1.8,
    cleanUi: false,
    software: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '-h' || k === '--help') {
      args.help = true;
      return args;
    }
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`Missing value for ${k}`);
      return argv[++i];
    };
    if (k === '--site') args.site = path.resolve(next());
    else if (k === '--out') args.out = path.resolve(next());
    else if (k === '--bgm') args.bgm = path.resolve(next());
    else if (k === '--duration') args.duration = parseFloat(next());
    else if (k === '--resolution') args.resolution = next().toLowerCase();
    else if (k === '--fps') args.fps = parseInt(next(), 10);
    else if (k === '--keyframes') args.keyframes = path.resolve(next());
    else if (k === '--bgm-volume') args.bgmVolume = parseFloat(next());
    else if (k === '--fade-in') args.fadeIn = parseFloat(next());
    else if (k === '--fade-out') args.fadeOut = parseFloat(next());
    else if (k === '--clean-ui') args.cleanUi = true;
    else if (k === '--software') args.software = true;
    else throw new Error(`Unknown option: ${k}`);
  }
  return args;
}

function getJpegDimensions(buf) {
  let i = 2;
  while (i < buf.length - 9) {
    if (buf[i] === 0xff) {
      const marker = buf[i + 1];
      if (marker === 0xc0 || marker === 0xc1 || marker === 0xc2) {
        return { height: buf.readUInt16BE(i + 5), width: buf.readUInt16BE(i + 7) };
      }
      if (marker === 0xd8 || marker === 0xd9) {
        i += 2;
        continue;
      }
      const segLen = buf.readUInt16BE(i + 2);
      i += 2 + segLen;
    } else {
      i++;
    }
  }
  return { width: 0, height: 0 };
}

function loadKeyframes(kfPath, durationSec) {
  let raw = DEFAULT_KEYFRAMES;
  if (kfPath) {
    const parsed = JSON.parse(fs.readFileSync(kfPath, 'utf-8'));
    raw = Array.isArray(parsed) ? parsed : parsed.keyframes;
    if (!Array.isArray(raw) || raw.length < 2) {
      throw new Error(`Invalid keyframes in ${kfPath}`);
    }
  }
  const srcEnd = raw[raw.length - 1][0] || durationSec;
  const scale = srcEnd > 0 ? durationSec / srcEnd : 1.0;
  return raw.map(([t, p]) => [Number(t) * scale, Number(p)]);
}

function sampleProgress(keyframes, tSec) {
  if (tSec <= keyframes[0][0]) return keyframes[0][1];
  for (let i = 0; i < keyframes.length - 1; i++) {
    const [t0, p0] = keyframes[i];
    const [t1, p1] = keyframes[i + 1];
    if (tSec <= t1) {
      const span = Math.max(1e-6, t1 - t0);
      const u = Math.max(0, Math.min(1, (tSec - t0) / span));
      const smooth = u * u * (3 - 2 * u);
      return p0 + (p1 - p0) * smooth;
    }
  }
  return keyframes[keyframes.length - 1][1];
}

async function resolveChromium() {
  const candidates = [];
  if (process.env.PLAYWRIGHT_MODULE_PATH) {
    candidates.push(process.env.PLAYWRIGHT_MODULE_PATH);
  }
  candidates.push('playwright');
  const scriptDir = path.dirname(new URL(import.meta.url).pathname);
  candidates.push(path.join(scriptDir, 'node_modules/playwright/index.mjs'));
  candidates.push(
    path.join(
      os.homedir(),
      '.gemini/config/plugins/demolab/skills/nano-banana-parallax/scripts/node_modules/playwright/index.mjs'
    )
  );

  for (const cand of candidates) {
    try {
      const spec = cand === 'playwright' ? cand : pathToFileURL(cand).href;
      const mod = await import(spec);
      if (mod && mod.chromium) return mod.chromium;
    } catch {
      // try next candidate
    }
  }
  throw new Error(
    'Unable to locate Playwright module. Set PLAYWRIGHT_MODULE_PATH or install playwright inside tools/node_modules.'
  );
}

function startStaticServer(siteDir) {
  return new Promise((resolve, reject) => {
    const rootResolved = path.resolve(siteDir);
    const server = http.createServer((req, res) => {
      const rawPath = (req.url || '/').split('?')[0];
      let reqPath;
      try {
        reqPath = decodeURIComponent(rawPath);
      } catch {
        res.writeHead(400);
        res.end('Bad Request');
        return;
      }
      const rel = reqPath === '/' ? 'index.html' : reqPath.replace(/^\/+/, '');
      const full = path.resolve(rootResolved, rel);
      if (!full.startsWith(rootResolved + path.sep) && full !== rootResolved) {
        res.writeHead(403);
        res.end('Forbidden');
        return;
      }
      fs.readFile(full, (err, data) => {
        if (err) {
          res.writeHead(404);
          res.end('Not found');
          return;
        }
        const ext = path.extname(full).toLowerCase();
        res.writeHead(200, { 'Content-Type': MIME_TYPES[ext] || 'application/octet-stream' });
        res.end(data);
      });
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, url: `http://127.0.0.1:${addr.port}/` });
    });
  });
}

function buildFfmpegArgs({ preset, fps, duration, bgmPath, bgmVolume, fadeIn, fadeOut, outMp4, software }) {
  const videoCodec = software
    ? ['-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p']
    : ['-c:v', 'h264_videotoolbox', '-b:v', preset.bitrate, '-maxrate', preset.maxrate, '-profile:v', 'high', '-allow_sw', '1'];

  const audioInputs = bgmPath
    ? ['-i', bgmPath]
    : ['-f', 'lavfi', '-t', String(duration), '-i', 'anullsrc=r=48000:cl=stereo'];

  const fadeOutStart = Math.max(0, duration - fadeOut);
  const audioFilter = bgmPath
    ? `volume=${bgmVolume.toFixed(2)},afade=t=in:st=0:d=${fadeIn.toFixed(2)},afade=t=out:st=${fadeOutStart.toFixed(2)}:d=${fadeOut.toFixed(2)}`
    : 'anull';

  return [
    '-y',
    '-f', 'image2pipe',
    '-vcodec', 'mjpeg',
    '-r', String(fps),
    '-i', '-',
    ...audioInputs,
    '-t', String(duration),
    '-vf', `scale=${preset.outW}:${preset.outH}:flags=lanczos,format=yuv420p`,
    '-af', audioFilter,
    ...videoCodec,
    '-colorspace', 'bt709',
    '-color_primaries', 'bt709',
    '-color_trc', 'bt709',
    '-color_range', 'tv',
    '-c:a', 'aac',
    '-b:a', '320k',
    '-ar', '48000',
    '-movflags', '+faststart',
    '-shortest',
    outMp4,
  ];
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    printUsage();
    return;
  }
  if (!args.site || !args.out) {
    printUsage();
    throw new Error('Both --site and --out are required.');
  }
  if (!fs.existsSync(path.join(args.site, 'index.html'))) {
    throw new Error(`Missing index.html in site directory: ${args.site}`);
  }
  if (args.bgm && !fs.existsSync(args.bgm)) {
    throw new Error(`Missing BGM file: ${args.bgm}`);
  }
  const preset = RESOLUTION_PRESETS[args.resolution];
  if (!preset) {
    throw new Error(`Unsupported --resolution "${args.resolution}". Choose 720p, 1080p, or 4k.`);
  }

  const fps = args.fps || preset.defaultFps;
  const duration = Number(args.duration);
  const totalFrames = Math.max(1, Math.round(fps * duration));
  const keyframes = loadKeyframes(args.keyframes, duration);

  const chromium = await resolveChromium();
  const { server, url } = await startStaticServer(args.site);
  let browser;
  let ffmpegProc;
  let ffmpegExited = false;

  try {
    try {
      browser = await chromium.launch({ headless: true });
    } catch (launchErr) {
      const macChrome = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
      if (fs.existsSync(macChrome)) {
        browser = await chromium.launch({ headless: true, executablePath: macChrome });
      } else {
        throw launchErr;
      }
    }
    const context = await browser.newContext({
      viewport: preset.viewport,
      deviceScaleFactor: preset.dpr,
    });
    const page = await context.newPage();
    page.on('pageerror', (err) => console.error('Page error:', err.message));

    const targetUrl = args.cleanUi ? `${url}?cinema=1` : url;
    console.log(`Loading ${targetUrl}`);
    await page.goto(targetUrl, { waitUntil: 'networkidle', timeout: 30000 });
    await page.waitForSelector('#screenshot-ready', { state: 'attached', timeout: 25000 });
    await page.evaluate(() => document.fonts.ready);

    // Pre-decode all scene and wipe images to eliminate first-appearance stalls
    const decodeStats = await page.evaluate(async () => {
      const imgs = Array.from(document.querySelectorAll('.stage-frame img'));
      await Promise.all(
        imgs.map(async (img) => {
          if (!img.complete) {
            await new Promise((res) => {
              img.addEventListener('load', res, { once: true });
              img.addEventListener('error', res, { once: true });
            });
          }
          if (typeof img.decode === 'function') {
            await img.decode().catch(() => {});
          }
        })
      );
      return { total: imgs.length, loaded: imgs.filter((i) => i.naturalWidth > 0).length };
    });
    console.log('Pre-decoded stage layers:', decodeStats);
    await page.waitForTimeout(550);

    fs.mkdirSync(path.dirname(args.out), { recursive: true });
    const ffmpegArgs = buildFfmpegArgs({
      preset,
      fps,
      duration,
      bgmPath: args.bgm,
      bgmVolume: args.bgmVolume,
      fadeIn: args.fadeIn,
      fadeOut: args.fadeOut,
      outMp4: args.out,
      software: args.software,
    });
    ffmpegProc = spawn('ffmpeg', ffmpegArgs, { stdio: ['pipe', 'ignore', 'pipe'] });

    const MAX_STDERR_CHARS = 16384;
    let ffmpegStderr = '';
    ffmpegProc.stderr.on('data', (chunk) => {
      ffmpegStderr += chunk.toString();
      if (ffmpegStderr.length > MAX_STDERR_CHARS) {
        ffmpegStderr = ffmpegStderr.slice(-MAX_STDERR_CHARS);
      }
    });

    let ffmpegEarlyErr = null;
    let settleEarlyFailure = null;
    const earlyFailurePromise = new Promise((_, reject) => {
      settleEarlyFailure = reject;
    });
    // Prevent unhandled rejection if ffmpeg exits normally after loop completes
    earlyFailurePromise.catch(() => {});

    ffmpegProc.stdin.on('error', (err) => {
      if (!ffmpegEarlyErr) {
        ffmpegEarlyErr = new Error(`ffmpeg stdin error: ${err.message}; ${ffmpegStderr.slice(-800)}`);
        if (settleEarlyFailure) settleEarlyFailure(ffmpegEarlyErr);
      }
    });

    const ffmpegExitPromise = new Promise((resolve, reject) => {
      ffmpegProc.on('error', (err) => {
        ffmpegExited = true;
        const wrapped = new Error(`Failed to spawn ffmpeg: ${err.message}`);
        if (!ffmpegEarlyErr) {
          ffmpegEarlyErr = wrapped;
          if (settleEarlyFailure) settleEarlyFailure(wrapped);
        }
        reject(wrapped);
      });
      ffmpegProc.on('close', (code) => {
        ffmpegExited = true;
        if (code === 0) {
          resolve();
        } else {
          const err = new Error(`ffmpeg exited with code ${code}: ${ffmpegStderr.slice(-800)}`);
          if (!ffmpegEarlyErr) {
            ffmpegEarlyErr = err;
            if (settleEarlyFailure) settleEarlyFailure(err);
          }
          reject(err);
        }
      });
    });

    const maxScroll = await page.evaluate(() =>
      Math.max(1, document.documentElement.scrollHeight - window.innerHeight)
    );
    const midX = preset.viewport.width * 0.5;
    const midY = preset.viewport.height * 0.5;
    console.log(`Recording ${totalFrames} frames (${duration.toFixed(2)}s @ ${fps}fps, ${preset.outW}x${preset.outH})`);

    const tStart = Date.now();
    for (let f = 0; f < totalFrames; f++) {
      if (ffmpegEarlyErr) throw ffmpegEarlyErr;

      const tSec = f / fps;
      const p = sampleProgress(keyframes, tSec);
      const scrollY = Math.round(p * maxScroll);
      const ptrX = midX + Math.sin(tSec * 0.72) * (preset.viewport.width * 0.18);
      const ptrY = midY + Math.cos(tSec * 0.55) * (preset.viewport.height * 0.16);

      await page.evaluate(
        ({ y, px, py }) => {
          window.scrollTo(0, y);
          window.dispatchEvent(new PointerEvent('pointermove', { clientX: px, clientY: py }));
          return new Promise((resolve) => requestAnimationFrame(() => resolve()));
        },
        { y: scrollY, px: ptrX, py: ptrY }
      );

      const buf = await page.screenshot({ type: 'jpeg', quality: 94 });
      if (f === 0) {
        const meta = getJpegDimensions(buf);
        console.log(`Frame 0 dimensions: ${meta.width}x${meta.height} (${(buf.length / 1024).toFixed(1)} KB)`);
        if (meta.width !== preset.outW || meta.height !== preset.outH) {
          throw new Error(`Expected ${preset.outW}x${preset.outH} capture, got ${meta.width}x${meta.height}`);
        }
      }

      if (ffmpegEarlyErr || ffmpegExited) {
        throw ffmpegEarlyErr || new Error(`ffmpeg exited unexpectedly at frame ${f}: ${ffmpegStderr.slice(-800)}`);
      }
      if (!ffmpegProc.stdin.write(buf)) {
        await Promise.race([
          new Promise((resolve) => ffmpegProc.stdin.once('drain', resolve)),
          earlyFailurePromise,
        ]);
      }

      if ((f + 1) % 180 === 0 || f === totalFrames - 1) {
        const elapsed = ((Date.now() - tStart) / 1000).toFixed(1);
        console.log(`Captured ${f + 1}/${totalFrames} frames (p=${p.toFixed(3)}, ${elapsed}s elapsed)`);
      }
    }

    ffmpegProc.stdin.end();
    await ffmpegExitPromise;
    console.log('Recorded parallax video ->', args.out);
  } finally {
    if (ffmpegProc && !ffmpegExited) {
      try {
        ffmpegProc.stdin.destroy();
      } catch {
        // ignore
      }
      try {
        ffmpegProc.kill('SIGKILL');
      } catch {
        // ignore
      }
    }
    if (browser) {
      try {
        await browser.close();
      } catch {
        // ignore
      }
    }
    try {
      server.close();
    } catch {
      // ignore
    }
  }
}

main().catch((err) => {
  console.error(err.message || err);
  process.exit(1);
});
