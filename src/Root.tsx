import React from 'react';
import {Composition} from 'remotion';
import {Video, VideoProps} from './Video';

const FPS = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Vid"
      component={Video}
      durationInFrames={FPS * 20}
      fps={FPS}
      width={1080}
      height={1920}
      defaultProps={{
        title: 'عنوان',
        accent: '#E9B44C',
        outro: 'زاد فيديو',
        scenes: [],
      } as VideoProps}
      calculateMetadata={({props}) => {
        const total = 60 + props.scenes.reduce((a, s) => a + s.frames, 0) + 66;
        return {durationInFrames: total, fps: FPS};
      }}
    />
  );
};
