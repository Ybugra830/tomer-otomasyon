/* eslint-disable react/prop-types */
import { useEffect, useState } from 'react';
import { api } from '../services/api';

const AuthenticatedAudioPlayer = ({ src, className = 'w-full h-10', preload = 'metadata' }) => {
  const [blobUrl, setBlobUrl] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    if (!src) {
      setBlobUrl('');
      setLoadError('');
      return undefined;
    }

    let isActive = true;
    let createdObjectUrl = '';
    const controller = new AbortController();

    const loadAudio = async () => {
      setIsLoading(true);
      setLoadError('');
      try {
        const response = await api.get(src, {
          responseType: 'blob',
          signal: controller.signal,
        });
        if (!isActive) return;
        createdObjectUrl = window.URL.createObjectURL(response.data);
        setBlobUrl(createdObjectUrl);
      } catch (err) {
        if (err.code === 'ERR_CANCELED' || !isActive) return;
        setBlobUrl('');
        setLoadError(err.response?.data?.error || 'Ses kaydı yüklenemedi.');
      } finally {
        if (isActive) setIsLoading(false);
      }
    };

    loadAudio();

    return () => {
      isActive = false;
      controller.abort();
      if (createdObjectUrl) {
        window.URL.revokeObjectURL(createdObjectUrl);
      }
    };
  }, [src]);

  if (!src) return null;
  if (loadError) {
    return <span className="text-xs font-semibold text-rose-600">{loadError}</span>;
  }
  if (isLoading || !blobUrl) {
    return <span className="text-xs font-semibold text-amber-700 animate-pulse">Ses kaydı yükleniyor...</span>;
  }

  return (
    <audio controls src={blobUrl} preload={preload} className={className}>
      Tarayıcınız ses oynatmayı desteklemiyor.
    </audio>
  );
};

export default AuthenticatedAudioPlayer;
