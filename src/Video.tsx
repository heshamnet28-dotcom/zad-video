import React from 'react';
import {
  AbsoluteFill,
  Img,
  staticFile,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
  Sequence,
  Easing,
} from 'remotion';

export type Scene = {text: string; img: string; frames: number; source?: string};
export type VideoProps = {title: string; accent: string; outro: string; scenes: Scene[]};

export const INTRO = 60;
export const OUTRO = 66;
const BG = '#070A12';

const wrap: React.CSSProperties = {
  fontFamily: "'Cairo','Noto Sans Arabic',sans-serif",
  direction: 'rtl',
};

const SceneLayer: React.FC<{scene: Scene; index: number; accent: string}> = ({scene, index, accent}) => {
  const frame = useCurrentFrame();
  const d = scene.frames;
  const zoomIn = index % 2 === 0;
  const zoom = interpolate(frame, [0, d], zoomIn ? [1.04, 1.14] : [1.14, 1.04], {
    easing: Easing.inOut(Easing.ease),
    extrapolateRight: 'clamp',
  });
  const pan = interpolate(frame, [0, d], zoomIn ? [-12, 12] : [12, -12], {extrapolateRight: 'clamp'});
  const fadeIn = interpolate(frame, [0, 9], [0, 1], {extrapolateRight: 'clamp'});
  const fadeOut = interpolate(frame, [d - 9, d], [1, 0], {extrapolateRight: 'clamp'});
  const opacity = Math.min(fadeIn, fadeOut);

  const words = scene.text.split(/\s+/).filter(Boolean);
  const stagger = Math.min(6, Math.max(2, Math.floor((d * 0.35) / Math.max(1, words.length))));
  const bar = interpolate(frame, [2, 26], [0, 132], {easing: Easing.out(Easing.cubic), extrapolateRight: 'clamp'});

  return (
    <AbsoluteFill style={{opacity, backgroundColor: BG}}>
      {scene.img ? (
        <AbsoluteFill style={{overflow: 'hidden'}}>
          <Img
            src={staticFile(scene.img)}
            style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${zoom}) translateX(${pan}px)`}}
          />
        </AbsoluteFill>
      ) : (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 70% 20%, ${accent}33 0%, transparent 55%), linear-gradient(160deg,#101a2e 0%,#070A12 70%)`,
          }}
        />
      )}
      <AbsoluteFill
        style={{
          background:
            'linear-gradient(to top, rgba(5,8,14,0.95) 0%, rgba(5,8,14,0.72) 30%, rgba(5,8,14,0.08) 64%, rgba(5,8,14,0.42) 100%)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: 80,
          right: 80,
          bottom: 250,
          ...wrap,
        }}
      >
        <div style={{width: bar, height: 10, borderRadius: 6, backgroundColor: accent, marginBottom: 34, marginRight: 4}} />
        <div style={{fontSize: 74, fontWeight: 900, color: '#FFFFFF', lineHeight: 1.55, textShadow: '0 6px 30px rgba(0,0,0,0.75)'}}>
          {words.map((w, i) => {
            const start = 6 + i * stagger;
            const o = interpolate(frame, [start, start + 10], [0, 1], {extrapolateRight: 'clamp', extrapolateLeft: 'clamp'});
            const y = interpolate(frame, [start, start + 12], [16, 0], {extrapolateRight: 'clamp', extrapolateLeft: 'clamp'});
            return (
              <span key={i} style={{opacity: o, display: 'inline-block', transform: `translateY(${y}px)`, marginLeft: 14}}>
                {w}
              </span>
            );
          })}
        </div>
        {scene.source ? (
          <div
            style={{
              marginTop: 26,
              fontSize: 42,
              fontWeight: 700,
              color: '#F4D48A',
              opacity: interpolate(frame, [Math.round(d * 0.3), Math.round(d * 0.3) + 14], [0, 1], {
                extrapolateRight: 'clamp',
                extrapolateLeft: 'clamp',
              }),
            }}
          >
            {scene.source}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

const Intro: React.FC<{title: string; accent: string}> = ({title, accent}) => {
  const frame = useCurrentFrame();
  const op = interpolate(frame, [0, 14], [0, 1], {extrapolateRight: 'clamp'});
  const rise = interpolate(frame, [0, 26], [46, 0], {easing: Easing.out(Easing.cubic), extrapolateRight: 'clamp'});
  const line = interpolate(frame, [14, 44], [0, 190], {easing: Easing.out(Easing.cubic), extrapolateRight: 'clamp'});
  const glow = interpolate(frame, [0, 60], [0.12, 0.34], {extrapolateRight: 'clamp'});
  const size = title.length > 26 ? 74 : title.length > 16 ? 90 : 104;
  return (
    <AbsoluteFill style={{backgroundColor: BG, ...wrap}}>
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 42%, ${accent}${Math.round(glow * 255).toString(16).padStart(2, '0')} 0%, transparent 58%)`,
        }}
      />
      <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', padding: '0 90px'}}>
        <div style={{opacity: op * 0.75, fontSize: 40, fontWeight: 700, color: accent, letterSpacing: 2, marginBottom: 30}}>
          زاد فيديو
        </div>
        <div
          style={{
            opacity: op,
            transform: `translateY(${rise}px)`,
            fontSize: size,
            fontWeight: 900,
            color: '#fff',
            textAlign: 'center',
            lineHeight: 1.42,
            textShadow: '0 10px 40px rgba(0,0,0,0.6)',
          }}
        >
          {title}
        </div>
        <div style={{width: line, height: 8, borderRadius: 5, backgroundColor: accent, marginTop: 40}} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const Outro: React.FC<{accent: string; outro: string}> = ({accent, outro}) => {
  const frame = useCurrentFrame();
  const op = interpolate(frame, [0, 16], [0, 1], {extrapolateRight: 'clamp'});
  const rise = interpolate(frame, [0, 30], [26, 0], {easing: Easing.out(Easing.cubic), extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{backgroundColor: BG, ...wrap, justifyContent: 'center', alignItems: 'center'}}>
      <AbsoluteFill
        style={{background: `radial-gradient(circle at 50% 50%, ${accent}2E 0%, transparent 60%)`}}
      />
      <div style={{opacity: op, transform: `translateY(${rise}px)`, textAlign: 'center'}}>
        <div style={{fontSize: 92, fontWeight: 900, color: '#fff'}}>{outro}</div>
        <div style={{marginTop: 22, fontSize: 40, fontWeight: 600, color: accent, opacity: 0.9}}>من فكرة… لفيديو جاهز</div>
      </div>
    </AbsoluteFill>
  );
};

export const Video: React.FC<VideoProps> = ({title, accent, outro, scenes}) => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  let cursor = INTRO;
  const progress = Math.min(1, frame / Math.max(1, durationInFrames - 1));
  return (
    <AbsoluteFill style={{backgroundColor: BG}}>
      <Sequence durationInFrames={INTRO}>
        <Intro title={title} accent={accent} />
      </Sequence>
      {scenes.map((s, i) => {
        const from = cursor;
        cursor += s.frames;
        return (
          <Sequence key={i} from={from} durationInFrames={s.frames}>
            <SceneLayer scene={s} index={i} accent={accent} />
          </Sequence>
        );
      })}
      <Sequence from={cursor} durationInFrames={OUTRO}>
        <Outro accent={accent} outro={outro} />
      </Sequence>
      <AbsoluteFill style={{pointerEvents: 'none'}}>
        <div style={{position: 'absolute', top: 0, left: 0, height: 6, width: `${progress * 100}%`, backgroundColor: accent, opacity: 0.9}} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
