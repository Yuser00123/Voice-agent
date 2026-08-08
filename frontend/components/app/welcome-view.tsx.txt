'use client';

import React, { useEffect, useMemo, useRef } from 'react';
import { Button } from '@/components/ui/button';
import { useSessionContext, useVoiceAssistant } from '@livekit/components-react';

interface WelcomeViewProps {
  onStartCall: () => void;
  startButtonText?: string;
}

export const WelcomeView: React.FC<WelcomeViewProps> = ({ onStartCall, startButtonText }) => {
  const { isConnected } = useSessionContext();
  const { state } = useVoiceAssistant();
  const hadConnectedRef = useRef(false);

  useEffect(() => {
    if (isConnected) {
      hadConnectedRef.current = true;
    }
  }, [isConnected]);

  const currentState = useMemo(() => {
    if (isConnected) {
      return state || 'ready';
    }
    if (hadConnectedRef.current) {
      return state === 'failed' ? 'failed' : 'disconnected';
    }
    return 'ready';
  }, [isConnected, state]);

  const getStateDetails = () => {
    switch (currentState) {
      case 'connecting':
        return {
          label: 'Connecting...',
          desc: 'Establishing secure connection to Swasthya Saarthi...',
          color: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
          dot: 'bg-amber-400 animate-ping',
        };
      case 'listening':
        return {
          label: 'Listening',
          desc: 'Swasthya Saarthi is listening. Speak clearly to begin.',
          color: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
          dot: 'bg-emerald-400 animate-pulse',
        };
      case 'speaking':
      case 'thinking':
        return {
          label: 'Speaking',
          desc: 'Swasthya Saarthi is sharing guidance for your request.',
          color: 'bg-teal-500/20 text-teal-300 border-teal-500/30',
          dot: 'bg-teal-400 animate-bounce',
        };
      case 'failed':
        return {
          label: 'Connection Failed',
          desc: 'Unable to connect right now. Please try again.',
          color: 'bg-rose-500/20 text-rose-400 border-rose-500/30',
          dot: 'bg-rose-400',
        };
      default:
        return {
          label: 'Ready',
          desc: 'Ready to assist with health access and appointment support.',
          color: 'bg-teal-500/10 text-teal-400 border-teal-500/20',
          dot: 'bg-teal-400',
        };
    }
  };

  const status = getStateDetails();

  const buttonLabel =
    currentState === 'connecting'
      ? 'Connecting...'
      : currentState === 'disconnected'
      ? '🔄 Start New Call'
      : startButtonText ?? '📞 Start Talking';

  return (
    <div className="relative flex min-h-[100vh] items-center justify-center overflow-hidden px-4 py-16 text-center">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_left,_rgba(56,189,248,0.18),_transparent_30%),radial-gradient(circle_at_bottom_right,_rgba(16,185,129,0.16),_transparent_25%)]" />
      <div className="relative z-10 w-full max-w-3xl rounded-[2rem] border border-slate-800/80 bg-slate-950/95 px-8 py-14 shadow-[0_40px_120px_-50px_rgba(15,23,42,0.9)] backdrop-blur-xl">
        <div className="inline-flex items-center gap-2 px-3 py-1 mb-6 text-xs font-semibold tracking-wide text-cyan-200 uppercase rounded-full bg-slate-900/90 border border-slate-700/80 shadow-sm">
          🏥 Health Access Assistant
        </div>

        <div className="flex flex-col items-center gap-5 mb-8">
          <div className="relative inline-flex h-32 w-32 items-center justify-center rounded-full bg-gradient-to-br from-cyan-500/15 to-slate-800/80 text-white shadow-[0_25px_60px_-30px_rgba(14,165,233,0.8)] ring-1 ring-cyan-400/20">
            <span className="text-5xl">👩🏽‍⚕️</span>
          </div>
          <div>
            <h1 className="text-3xl md:text-5xl font-extrabold tracking-tight text-white">
              Swasthya Saarthi
            </h1>
            <p className="text-sm text-slate-400 mt-3">
              Your trusted voice health navigator for local clinic support.
            </p>
          </div>
        </div>

        <p className="mx-auto max-w-xl text-sm text-slate-300 mb-10 leading-7">
          Your 24/7 bilingual voice guide for appointment help, clinic information, and basic health awareness.
        </p>

        <div className={`mx-auto w-full max-w-sm p-5 rounded-[1.75rem] border backdrop-blur-md mb-8 ${status.color}`}>
          <div className="flex items-center justify-center gap-3 mb-2">
            <span className={`w-3 h-3 rounded-full ${status.dot}`} />
            <span className="text-sm font-semibold uppercase tracking-[0.28em]">{status.label}</span>
          </div>
          <p className="text-sm leading-6 text-slate-200">{status.desc}</p>
        </div>

        <Button
          onClick={onStartCall}
          disabled={currentState === 'connecting'}
          className="mx-auto px-9 py-4 text-base font-semibold text-slate-950 bg-cyan-400 hover:bg-cyan-300 rounded-2xl shadow-xl shadow-cyan-500/20 transition-all active:scale-95"
        >
          {buttonLabel}
        </Button>

        <p className="mt-10 text-xs text-slate-400 max-w-xs mx-auto">
          Ask about clinic schedules, health awareness, or booking assistance in English or Hinglish.
        </p>
      </div>
    </div>
  );
};
