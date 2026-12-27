import {
  Button,
  Form,
  FormRow,
  Icon,
  InputSwitch,
  InputText,
  Loader,
  RangeSlider,
  ScrollBox,
  Section,
  Select,
  Spacer,
  TextArea,
} from '@components';
import { useDialog } from '@features/Dialogs';
import { useNebula } from '@features/Nebula';
import { getErrorDetail } from '@lib/utils';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { toast } from 'react-toastify';

import {
  Card,
  CardHeader,
  FillGrid,
  InlineRow,
  MetaGrid,
  MetaItem,
  Notice,
  PageBody,
  PathTable,
  SliderRow,
  StatusBadge,
  TwoColGrid,
  XmlPreview,
} from './CasparCG.styled';
import type {
  CasparCGFill,
  CasparCGMixerState,
  CasparCGOverlaySettings,
  CasparCGResponse,
  CasparCGSettings,
} from './types';

import nebula from '@/nebula';

const STATUS_META: Record<
  string,
  { label: string; tone: 'ok' | 'warn' | 'err' | 'muted' }
> = {
  running: { label: 'Funcionando', tone: 'ok' },
  starting: { label: 'Iniciando…', tone: 'warn' },
  stopped: { label: 'Detenido', tone: 'muted' },
  failed: { label: 'Error', tone: 'err' },
  external: { label: 'Externo', tone: 'muted' },
};

const STRETCH_LABELS: Record<string, string> = {
  none: 'Sin escalado',
  fill: 'Rellenar (fill)',
  uniform: 'Uniforme (sin recorte)',
  uniform_to_fill: 'Uniforme a llenar',
};

const PATH_LABELS: Record<string, string> = {
  media_path: 'Medios',
  log_path: 'Registros',
  data_path: 'Datos',
  template_path: 'Plantillas',
};

const DEFAULT_FILL: CasparCGFill = { x: 0, y: 0, sx: 1, sy: 1 };

const toOptions = (values: string[], labels?: Record<string, string>) =>
  values.map((value) => ({ value, title: labels?.[value] ?? value }));

const clamp = (value: number, min: number, max: number) =>
  Math.min(max, Math.max(min, value));

const parseFpsFromMode = (mode: string): number | null => {
  const match = /[pi](\d{4})$/i.exec(mode);
  if (match) return Number(match[1]) / 100;
  if (mode.toUpperCase() === 'PAL') return 25;
  if (mode.toUpperCase() === 'NTSC') return 29.97;
  return null;
};

const CasparCGPage: React.FC = () => {
  const { setPageTitle } = useNebula();
  const showDialog = useDialog();

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [data, setData] = useState<CasparCGResponse | null>(null);
  const [draft, setDraft] = useState<CasparCGSettings | null>(null);
  const [selectedChannelId, setSelectedChannelId] = useState<number | null>(null);
  const [mixerLayer, setMixerLayer] = useState<number>(10);
  const [mixerDraft, setMixerDraft] = useState<CasparCGMixerState | null>(null);
  const [overlayDraft, setOverlayDraft] = useState<CasparCGOverlaySettings | null>(
    null
  );
  const [showXml, setShowXml] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lastVolumeRef = useRef<number>(1);
  const pollRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const applyResponse = useCallback(
    (payload: CasparCGResponse, syncDraft: boolean) => {
      setData(payload);
      setError(null);
      if (syncDraft) {
        setDraft(payload.settings);
      }
      setMixerDraft(payload.mixer);
      setOverlayDraft(payload.overlay);
      if (payload.mixer.volume > 0.01) {
        lastVolumeRef.current = payload.mixer.volume;
      }
      if (selectedChannelId === null && payload.channels.length > 0) {
        setSelectedChannelId(payload.channels[0].id);
        setMixerLayer(payload.channels[0].caspar_feed_layer);
      }
    },
    [selectedChannelId]
  );

  const fetchStatus = useCallback(
    async (opts?: { syncDraft?: boolean; channelId?: number | null }) => {
      const syncDraft = opts?.syncDraft ?? false;
      const idChannel = opts?.channelId ?? selectedChannelId;
      try {
        const response = await nebula.request('casparcg', {
          action: 'status',
          ...(idChannel ? { id_channel: idChannel } : {}),
        });
        const payload = response.data as CasparCGResponse;
        applyResponse(payload, syncDraft);
        return payload;
      } catch (err: unknown) {
        const detail = getErrorDetail(err, 'No se pudo cargar CasparCG');
        setError(detail);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [applyResponse, selectedChannelId]
  );

  useEffect(() => {
    setPageTitle('CasparCG');
    void fetchStatus({ syncDraft: true });
    return () => {
      if (pollRef.current) clearTimeout(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [setPageTitle]);

  const pollUntilReady = useCallback(
    (initialAttempt = 0) => {
      if (pollRef.current) clearTimeout(pollRef.current);
      const schedule = (attempt: number) => {
        if (attempt >= 20) return;
        pollRef.current = setTimeout(() => {
          void fetchStatus({ syncDraft: false }).then((payload) => {
            if (!payload) return;
            if (payload.supervisor_status === 'starting') {
              schedule(attempt + 1);
            } else if (payload.supervisor_status === 'running' && payload.reachable) {
              toast.success('CasparCG está funcionando con la nueva configuración');
            } else if (payload.supervisor_status === 'failed') {
              toast.error(payload.caspar_error || 'CasparCG falló al reiniciar');
            }
          });
        }, 1500);
      };
      schedule(initialAttempt);
    },
    [fetchStatus]
  );

  const updateField = <K extends keyof CasparCGSettings>(
    key: K,
    value: CasparCGSettings[K]
  ) => {
    setDraft((prev) => (prev ? { ...prev, [key]: value } : prev));
  };

  const dirtyKeys = useMemo(() => {
    const changed = new Set<keyof CasparCGSettings>();
    if (!data || !draft) return changed;
    (Object.keys(data.settings) as Array<keyof CasparCGSettings>).forEach((key) => {
      if (data.settings[key] !== draft[key]) changed.add(key);
    });
    return changed;
  }, [data, draft]);

  const isDirty = dirtyKeys.size > 0;

  const activeChannel = useMemo(
    () =>
      data?.channels.find((ch) => ch.id === selectedChannelId) ??
      data?.channels[0] ??
      null,
    [data, selectedChannelId]
  );

  const fpsMismatchWarning = useMemo(() => {
    if (!draft || !activeChannel) return null;
    const modeFps = parseFpsFromMode(draft.video_mode);
    if (modeFps === null) return null;
    if (Math.abs(modeFps - activeChannel.fps) > 0.1) {
      return `El modo ${draft.video_mode} usa ${modeFps} fps, pero «${activeChannel.name}» está configurado a ${activeChannel.fps} fps en settings/channels.py.`;
    }
    return null;
  }, [draft, activeChannel]);

  const portsChangedWarning = useMemo(() => {
    if (!draft || !activeChannel) return null;
    if (draft.amcp_port !== activeChannel.caspar_port) {
      return `El puerto AMCP (${draft.amcp_port}) no coincide con settings/channels.py (${activeChannel.caspar_port}). Actualiza ambos o el control de playout perderá conexión.`;
    }
    return null;
  }, [draft, activeChannel]);

  const handleSave = async (restart: boolean) => {
    if (!draft) return;
    setBusy(true);
    try {
      const response = await nebula.request('casparcg', {
        action: 'save',
        id_channel: selectedChannelId ?? undefined,
        settings: draft,
        restart,
      });
      const payload = response.data as CasparCGResponse;
      applyResponse(payload, true);
      if (payload.message) toast.success(payload.message);
      if (payload.restart_triggered) {
        pollUntilReady(0);
      }
    } catch (err: unknown) {
      toast.error(getErrorDetail(err, 'No se pudo guardar la configuración'));
    } finally {
      setBusy(false);
    }
  };

  const handleRestart = () => {
    showDialog('confirm', 'Reiniciar CasparCG', {
      message:
        'Se reiniciará el motor de emisión CasparCG y la señal se cortará unos segundos. ¿Continuar?',
    })
      .then(() => {
        setBusy(true);
        void nebula
          .request('casparcg', {
            action: 'restart',
            id_channel: selectedChannelId ?? undefined,
          })
          .then((response) => {
            const payload = response.data as CasparCGResponse;
            applyResponse(payload, false);
            toast.info(payload.message || 'Reiniciando CasparCG…');
            pollUntilReady(0);
          })
          .catch((err: unknown) => {
            toast.error(getErrorDetail(err, 'No se pudo reiniciar CasparCG'));
          })
          .finally(() => {
            setBusy(false);
          });
      })
      .catch(() => {
        // dialog dismissed
      });
  };

  const handleResetDefaults = () => {
    showDialog('confirm', 'Restaurar valores por defecto', {
      message:
        'Se reemplazarán las propiedades guardadas de CasparCG por los valores por defecto de Nebula. ¿Continuar?',
    })
      .then(() => {
        setBusy(true);
        void nebula
          .request('casparcg', {
            action: 'reset',
            id_channel: selectedChannelId ?? undefined,
          })
          .then((response) => {
            const payload = response.data as CasparCGResponse;
            applyResponse(payload, true);
            toast.success(payload.message || 'Valores restaurados');
          })
          .catch((err: unknown) => {
            toast.error(getErrorDetail(err, 'No se pudo restaurar la configuración'));
          })
          .finally(() => {
            setBusy(false);
          });
      })
      .catch(() => {
        // dialog dismissed
      });
  };

  const sendMixer = async (mixer: Record<string, unknown>, quiet = false) => {
    const channel = activeChannel?.caspar_channel ?? 1;
    try {
      const response = await nebula.request('casparcg', {
        action: 'mixer',
        id_channel: selectedChannelId ?? undefined,
        mixer: { channel, layer: mixerLayer, ...mixer },
      });
      const payload = response.data as CasparCGResponse;
      applyResponse(payload, false);
      if (!quiet && payload.message) toast.success(payload.message);
    } catch (err: unknown) {
      toast.error(getErrorDetail(err, 'Error al enviar comando AMCP'));
    }
  };

  const handleClearLayer = () => {
    showDialog('confirm', 'Limpiar capa en vivo', {
      message: `Se enviará CLEAR ${activeChannel?.caspar_channel ?? 1}-${mixerLayer} a CasparCG y la imagen saldrá a negro de inmediato. ¿Continuar?`,
    })
      .then(() => {
        void sendMixer({ command: 'clear_layer' });
      })
      .catch(() => {
        // dialog dismissed
      });
  };

  const updateOverlay = <K extends keyof CasparCGOverlaySettings>(
    key: K,
    value: CasparCGOverlaySettings[K]
  ) => {
    setOverlayDraft((prev) => (prev ? { ...prev, [key]: value } : prev));
  };

  const overlayAction = async (
    action: 'overlay_save' | 'overlay_play_now' | 'overlay_clear'
  ) => {
    if (!overlayDraft) return;
    setBusy(true);
    try {
      const response = await nebula.request('casparcg', {
        action,
        id_channel: selectedChannelId ?? undefined,
        overlay: overlayDraft,
      });
      const payload = response.data as CasparCGResponse;
      applyResponse(payload, false);
      if (payload.message) toast.success(payload.message);
    } catch (err: unknown) {
      toast.error(getErrorDetail(err, 'No se pudo aplicar el anuncio automático'));
    } finally {
      setBusy(false);
    }
  };

  const handleChannelChange = (value: string | null) => {
    if (!value) return;
    const id = Number(value);
    setSelectedChannelId(id);
    const ch = data?.channels.find((item) => item.id === id);
    if (ch) setMixerLayer(ch.caspar_feed_layer);
    void fetchStatus({ syncDraft: false, channelId: id });
  };

  const statusMeta = STATUS_META[data?.supervisor_status ?? 'external'] ?? {
    label: data?.supervisor_status ?? 'Desconocido',
    tone: 'muted' as const,
  };

  if (loading) {
    return (
      <Section
        className="grow"
        style={{ alignItems: 'center', justifyContent: 'center' }}
      >
        <Loader />
      </Section>
    );
  }

  if (!data || !draft || !mixerDraft || !overlayDraft) {
    return (
      <Section className="grow">
        <PageBody>
          <Notice $tone="err">
            {error || 'No se pudo cargar el estado de CasparCG.'}
          </Notice>
          <InlineRow>
            <Button
              label="Reintentar"
              icon="refresh"
              onClick={() => void fetchStatus({ syncDraft: true })}
            />
          </InlineRow>
        </PageBody>
      </Section>
    );
  }

  const editDisabled = busy || !data.can_edit || !data.managed;
  const mixerDisabled = busy || !data.can_control_mixer || !data.reachable;
  const activeLayers = data.channel_info.layers ?? [];

  return (
    <Section className="grow" style={{ overflow: 'hidden' }}>
      <ScrollBox style={{ flex: 1 }}>
        <PageBody>
          {/* Estado y control */}
          <Card>
            <CardHeader>
              <Icon icon="live_tv" />
              <h2>Motor de emisión CasparCG</h2>
              <StatusBadge $tone={statusMeta.tone}>{statusMeta.label}</StatusBadge>
              {isDirty && (
                <StatusBadge $tone="warn">
                  {dirtyKeys.size} cambio{dirtyKeys.size === 1 ? '' : 's'} sin guardar
                </StatusBadge>
              )}
              <Spacer />
              <Button
                label="Actualizar"
                icon="refresh"
                disabled={busy}
                onClick={() => void fetchStatus({ syncDraft: false })}
              />
              {data.can_edit && data.managed && (
                <>
                  <Button
                    label="Reiniciar motor"
                    icon="restart_alt"
                    disabled={busy}
                    onClick={handleRestart}
                  />
                  <Button
                    label="Guardar"
                    icon="save"
                    disabled={editDisabled || !isDirty}
                    onClick={() => void handleSave(false)}
                  />
                  <Button
                    label="Guardar y reiniciar"
                    icon="bolt"
                    disabled={editDisabled}
                    onClick={() => void handleSave(true)}
                  />
                </>
              )}
            </CardHeader>

            {data.caspar_error && <Notice $tone="err">{data.caspar_error}</Notice>}
            {!data.managed && (
              <Notice $tone="info">
                Este servidor no encontró la carpeta de datos de Windows (run.json /
                casparcg). Puedes consultar y controlar el mezclador en vivo, pero la
                edición de casparcg.config requiere el lanzador de Nebula.
              </Notice>
            )}
            {data.managed && !data.can_edit && (
              <Notice $tone="info">
                Solo los administradores o usuarios con permiso de control de servicios
                pueden editar y reiniciar CasparCG.
              </Notice>
            )}
            {!data.reachable && data.amcp_error && (
              <Notice $tone="warn">
                AMCP no responde ({activeChannel?.caspar_host ?? '127.0.0.1'}:
                {activeChannel?.caspar_port ?? draft.amcp_port}): {data.amcp_error}
              </Notice>
            )}

            <MetaGrid>
              <MetaItem>
                <span className="label">Versión CasparCG</span>
                <span className="value">{data.version || '—'}</span>
              </MetaItem>
              <MetaItem>
                <span className="label">Modo activo (INFO)</span>
                <span className="value">{data.channel_info.video_mode || '—'}</span>
              </MetaItem>
              <MetaItem>
                <span className="label">NDI Runtime</span>
                <span className="value">
                  {data.ndi_available ? 'Instalado' : 'No detectado'}
                </span>
              </MetaItem>
              <MetaItem>
                <span className="label">En aire</span>
                <span className="value">
                  {activeLayers.length > 0
                    ? activeLayers
                        .map((item) => `L${item.layer}: ${item.foreground}`)
                        .join(' · ')
                    : '—'}
                </span>
              </MetaItem>
            </MetaGrid>
          </Card>

          {/* Mezclador en vivo */}
          <Card>
            <CardHeader>
              <Icon icon="tune" />
              <h2>Control en vivo (Mezclador AMCP)</h2>
              <Spacer />
              {data.channels.length > 1 && (
                <Select
                  options={data.channels.map((ch) => ({
                    value: String(ch.id),
                    title: ch.name,
                  }))}
                  value={selectedChannelId ? String(selectedChannelId) : null}
                  onChange={handleChannelChange}
                />
              )}
              <InlineRow>
                <span style={{ fontSize: 12, color: 'var(--color-text-dim)' }}>
                  Capa:
                </span>
                <input
                  type="number"
                  className="nb-input"
                  style={{ width: 72 }}
                  min={0}
                  max={9999}
                  value={mixerLayer}
                  onChange={(e) => {
                    const parsed = parseInt(e.target.value, 10);
                    setMixerLayer(Number.isFinite(parsed) ? clamp(parsed, 0, 9999) : 0);
                  }}
                />
              </InlineRow>
              <Button
                label="Restablecer mezclador"
                icon="settings_backup_restore"
                disabled={mixerDisabled}
                onClick={() => void sendMixer({ command: 'reset_mixer' })}
              />
              <Button
                label="Limpiar capa"
                icon="layers_clear"
                disabled={mixerDisabled}
                onClick={handleClearLayer}
              />
            </CardHeader>

            <Notice $tone="info">
              Los cambios de este bloque se aplican al instante sobre la capa{' '}
              <strong>
                {activeChannel?.caspar_channel ?? 1}-{mixerLayer}
              </strong>{' '}
              sin reiniciar CasparCG.
            </Notice>

            <TwoColGrid>
              <Form>
                <FormRow title="Volumen">
                  <SliderRow>
                    <RangeSlider
                      min={0}
                      max={2}
                      step={0.01}
                      disabled={mixerDisabled}
                      value={mixerDraft.volume}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        if (value > 0.01) lastVolumeRef.current = value;
                        setMixerDraft((prev) =>
                          prev ? { ...prev, volume: value } : prev
                        );
                      }}
                      onMouseUp={() =>
                        void sendMixer(
                          { command: 'volume', value: mixerDraft.volume },
                          true
                        )
                      }
                      onTouchEnd={() =>
                        void sendMixer(
                          { command: 'volume', value: mixerDraft.volume },
                          true
                        )
                      }
                      onKeyUp={() =>
                        void sendMixer(
                          { command: 'volume', value: mixerDraft.volume },
                          true
                        )
                      }
                    />
                    <span className="readout">
                      {Math.round(mixerDraft.volume * 100)}%
                    </span>
                    <Button
                      icon={mixerDraft.volume === 0 ? 'volume_off' : 'volume_up'}
                      disabled={mixerDisabled}
                      tooltip={
                        mixerDraft.volume === 0 ? 'Restaurar audio' : 'Silenciar'
                      }
                      onClick={() => {
                        const next =
                          mixerDraft.volume === 0
                            ? clamp(lastVolumeRef.current || 1, 0.1, 2)
                            : 0;
                        setMixerDraft((prev) =>
                          prev ? { ...prev, volume: next } : prev
                        );
                        void sendMixer({ command: 'volume', value: next });
                      }}
                    />
                  </SliderRow>
                </FormRow>

                <FormRow title="Opacidad">
                  <SliderRow>
                    <RangeSlider
                      min={0}
                      max={1}
                      step={0.01}
                      disabled={mixerDisabled}
                      value={mixerDraft.opacity}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        setMixerDraft((prev) =>
                          prev ? { ...prev, opacity: value } : prev
                        );
                      }}
                      onMouseUp={() =>
                        void sendMixer(
                          { command: 'opacity', value: mixerDraft.opacity },
                          true
                        )
                      }
                      onTouchEnd={() =>
                        void sendMixer(
                          { command: 'opacity', value: mixerDraft.opacity },
                          true
                        )
                      }
                      onKeyUp={() =>
                        void sendMixer(
                          { command: 'opacity', value: mixerDraft.opacity },
                          true
                        )
                      }
                    />
                    <span className="readout">
                      {Math.round(mixerDraft.opacity * 100)}%
                    </span>
                  </SliderRow>
                </FormRow>

                <FormRow title="Brillo">
                  <SliderRow>
                    <RangeSlider
                      min={0}
                      max={2}
                      step={0.01}
                      disabled={mixerDisabled}
                      value={mixerDraft.brightness}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        setMixerDraft((prev) =>
                          prev ? { ...prev, brightness: value } : prev
                        );
                      }}
                      onMouseUp={() =>
                        void sendMixer(
                          { command: 'brightness', value: mixerDraft.brightness },
                          true
                        )
                      }
                      onTouchEnd={() =>
                        void sendMixer(
                          { command: 'brightness', value: mixerDraft.brightness },
                          true
                        )
                      }
                      onKeyUp={() =>
                        void sendMixer(
                          { command: 'brightness', value: mixerDraft.brightness },
                          true
                        )
                      }
                    />
                    <span className="readout">
                      {Math.round(mixerDraft.brightness * 100)}%
                    </span>
                  </SliderRow>
                </FormRow>
              </Form>

              <Form>
                <FormRow title="Contraste">
                  <SliderRow>
                    <RangeSlider
                      min={0}
                      max={2}
                      step={0.01}
                      disabled={mixerDisabled}
                      value={mixerDraft.contrast}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        setMixerDraft((prev) =>
                          prev ? { ...prev, contrast: value } : prev
                        );
                      }}
                      onMouseUp={() =>
                        void sendMixer(
                          { command: 'contrast', value: mixerDraft.contrast },
                          true
                        )
                      }
                      onTouchEnd={() =>
                        void sendMixer(
                          { command: 'contrast', value: mixerDraft.contrast },
                          true
                        )
                      }
                      onKeyUp={() =>
                        void sendMixer(
                          { command: 'contrast', value: mixerDraft.contrast },
                          true
                        )
                      }
                    />
                    <span className="readout">
                      {Math.round(mixerDraft.contrast * 100)}%
                    </span>
                  </SliderRow>
                </FormRow>

                <FormRow title="Saturación">
                  <SliderRow>
                    <RangeSlider
                      min={0}
                      max={2}
                      step={0.01}
                      disabled={mixerDisabled}
                      value={mixerDraft.saturation}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        setMixerDraft((prev) =>
                          prev ? { ...prev, saturation: value } : prev
                        );
                      }}
                      onMouseUp={() =>
                        void sendMixer(
                          { command: 'saturation', value: mixerDraft.saturation },
                          true
                        )
                      }
                      onTouchEnd={() =>
                        void sendMixer(
                          { command: 'saturation', value: mixerDraft.saturation },
                          true
                        )
                      }
                      onKeyUp={() =>
                        void sendMixer(
                          { command: 'saturation', value: mixerDraft.saturation },
                          true
                        )
                      }
                    />
                    <span className="readout">
                      {Math.round(mixerDraft.saturation * 100)}%
                    </span>
                  </SliderRow>
                </FormRow>

                <FormRow title="Posición y escala (FILL)">
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    <FillGrid>
                      <label>
                        X
                        <input
                          type="number"
                          className="nb-input"
                          step="0.01"
                          min={-2}
                          max={2}
                          disabled={mixerDisabled}
                          value={mixerDraft.fill.x}
                          onChange={(e) => {
                            const x = Number(e.target.value);
                            setMixerDraft((prev) =>
                              prev ? { ...prev, fill: { ...prev.fill, x } } : prev
                            );
                          }}
                        />
                      </label>
                      <label>
                        Y
                        <input
                          type="number"
                          className="nb-input"
                          step="0.01"
                          min={-2}
                          max={2}
                          disabled={mixerDisabled}
                          value={mixerDraft.fill.y}
                          onChange={(e) => {
                            const y = Number(e.target.value);
                            setMixerDraft((prev) =>
                              prev ? { ...prev, fill: { ...prev.fill, y } } : prev
                            );
                          }}
                        />
                      </label>
                      <label>
                        Escala X
                        <input
                          type="number"
                          className="nb-input"
                          step="0.01"
                          min={0.05}
                          max={4}
                          disabled={mixerDisabled}
                          value={mixerDraft.fill.sx}
                          onChange={(e) => {
                            const sx = Number(e.target.value);
                            setMixerDraft((prev) =>
                              prev ? { ...prev, fill: { ...prev.fill, sx } } : prev
                            );
                          }}
                        />
                      </label>
                      <label>
                        Escala Y
                        <input
                          type="number"
                          className="nb-input"
                          step="0.01"
                          min={0.05}
                          max={4}
                          disabled={mixerDisabled}
                          value={mixerDraft.fill.sy}
                          onChange={(e) => {
                            const sy = Number(e.target.value);
                            setMixerDraft((prev) =>
                              prev ? { ...prev, fill: { ...prev.fill, sy } } : prev
                            );
                          }}
                        />
                      </label>
                    </FillGrid>
                    <InlineRow>
                      <Button
                        label="Aplicar FILL"
                        icon="check"
                        disabled={mixerDisabled}
                        onClick={() =>
                          void sendMixer({ command: 'fill', fill: mixerDraft.fill })
                        }
                      />
                      <Button
                        label="Centrar"
                        icon="crop_free"
                        disabled={mixerDisabled}
                        onClick={() => {
                          setMixerDraft((prev) =>
                            prev ? { ...prev, fill: { ...DEFAULT_FILL } } : prev
                          );
                          void sendMixer({ command: 'fill', fill: DEFAULT_FILL });
                        }}
                      />
                    </InlineRow>
                  </div>
                </FormRow>
              </Form>
            </TwoColGrid>
          </Card>

          {/* Configuración de casparcg.config */}
          <TwoColGrid>
            <Card>
              <CardHeader>
                <Icon icon="videocam" />
                <h2>Vídeo y salida NDI</h2>
              </CardHeader>
              {fpsMismatchWarning && <Notice $tone="warn">{fpsMismatchWarning}</Notice>}
              <Form>
                <FormRow
                  title="Modo de vídeo"
                  changed={dirtyKeys.has('video_mode')}
                  tooltip="Debe coincidir con el FPS configurado en settings/channels.py"
                >
                  <Select
                    options={toOptions(data.video_modes)}
                    value={draft.video_mode}
                    disabled={editDisabled}
                    onChange={(value) => {
                      if (value) updateField('video_mode', value);
                    }}
                  />
                </FormRow>

                <FormRow
                  section="Salida NDI (vMix / OBS DistroAV)"
                  title="Activar NDI"
                  changed={dirtyKeys.has('ndi_enabled')}
                >
                  <InputSwitch
                    value={draft.ndi_enabled}
                    disabled={editDisabled}
                    onChange={(value) => {
                      updateField('ndi_enabled', value);
                    }}
                  />
                </FormRow>

                {!data.ndi_available && draft.ndi_enabled && (
                  <div style={{ gridColumn: '1 / -1' }}>
                    <Notice $tone="warn">
                      NDI Runtime no está instalado en este equipo; aunque esté activo,
                      Nebula omitirá el consumidor NDI hasta que lo instales.
                    </Notice>
                  </div>
                )}

                <FormRow title="Nombre NDI" changed={dirtyKeys.has('ndi_name')}>
                  <InputText
                    value={draft.ndi_name}
                    disabled={editDisabled || !draft.ndi_enabled}
                    onChange={(value) => {
                      updateField('ndi_name', value);
                    }}
                  />
                </FormRow>

                <FormRow
                  title="Permitir campos"
                  changed={dirtyKeys.has('ndi_allow_fields')}
                  tooltip="Solo útil en modos entrelazados (1080i / PAL / NTSC)"
                >
                  <InputSwitch
                    value={draft.ndi_allow_fields}
                    disabled={editDisabled || !draft.ndi_enabled}
                    onChange={(value) => {
                      updateField('ndi_allow_fields', value);
                    }}
                  />
                </FormRow>
              </Form>
            </Card>

            <Card style={{ gridColumn: '1 / -1' }}>
              <CardHeader>
                <Icon icon="live_tv" />
                <h2>Anuncio automático sobreimpreso</h2>
                <Spacer />
                <Button
                  label="Guardar"
                  icon="save"
                  disabled={busy}
                  onClick={() => void overlayAction('overlay_save')}
                />
                <Button
                  label="Probar ahora"
                  icon="play_arrow"
                  disabled={busy || !data.reachable}
                  onClick={() => void overlayAction('overlay_play_now')}
                />
                <Button
                  label="Quitar anuncio"
                  icon="layers_clear"
                  disabled={busy || !data.reachable}
                  onClick={() => void overlayAction('overlay_clear')}
                />
              </CardHeader>
              <Notice $tone="info">
                Cada <strong>{overlayDraft.interval_minutes} min</strong> se pone un
                anuncio sobre la emisión en la capa{' '}
                <strong>
                  {overlayDraft.channel}-{overlayDraft.layer}
                </strong>
                . Se quita solo al terminar. «Probar ahora» lo lanza sin esperar.
              </Notice>
              <TwoColGrid>
                <Form>
                  <FormRow title="Activar anuncio automático">
                    <InputSwitch
                      value={overlayDraft.enabled}
                      disabled={busy}
                      onChange={(value) => {
                        updateOverlay('enabled', value);
                      }}
                    />
                  </FormRow>
                  <FormRow title="Carpeta de anuncios">
                    <Select
                      options={data.folders.map((folder) => ({
                        value: String(folder.id),
                        title: folder.name,
                      }))}
                      value={
                        overlayDraft.folder_id === null
                          ? null
                          : String(overlayDraft.folder_id)
                      }
                      onChange={(value) => {
                        updateOverlay('folder_id', value ? Number(value) : null);
                      }}
                    />
                  </FormRow>
                  <FormRow title="Cada cuántos minutos">
                    <input
                      type="number"
                      className="nb-input"
                      style={{ width: 110 }}
                      min={1}
                      max={240}
                      value={overlayDraft.interval_minutes}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        if (Number.isFinite(value)) {
                          updateOverlay('interval_minutes', clamp(value, 1, 240));
                        }
                      }}
                    />
                  </FormRow>
                  <FormRow title="Solo cuando hay emisión al aire">
                    <InputSwitch
                      value={overlayDraft.only_when_on_air}
                      disabled={busy}
                      onChange={(value) => {
                        updateOverlay('only_when_on_air', value);
                      }}
                    />
                  </FormRow>
                  <FormRow title="Duración máxima (s; 0 = completa)">
                    <input
                      type="number"
                      className="nb-input"
                      style={{ width: 110 }}
                      min={0}
                      max={600}
                      value={overlayDraft.max_duration_sec}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        if (Number.isFinite(value)) {
                          updateOverlay('max_duration_sec', clamp(value, 0, 600));
                        }
                      }}
                    />
                  </FormRow>
                </Form>
                <Form>
                  <FormRow title="Opacidad (0 – 1)">
                    <input
                      type="number"
                      className="nb-input"
                      style={{ width: 110 }}
                      min={0.05}
                      max={1}
                      step={0.05}
                      value={overlayDraft.opacity}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        if (Number.isFinite(value)) {
                          updateOverlay('opacity', clamp(value, 0.05, 1));
                        }
                      }}
                    />
                  </FormRow>
                  <FormRow title="Volumen (0 – 2)">
                    <input
                      type="number"
                      className="nb-input"
                      style={{ width: 110 }}
                      min={0}
                      max={2}
                      step={0.05}
                      value={overlayDraft.volume}
                      onChange={(e) => {
                        const value = Number(e.target.value);
                        if (Number.isFinite(value)) {
                          updateOverlay('volume', clamp(value, 0, 2));
                        }
                      }}
                    />
                  </FormRow>
                  <FormRow title="Posición X / Y">
                    <InlineRow>
                      <input
                        type="number"
                        className="nb-input"
                        style={{ width: 90 }}
                        step={0.01}
                        value={overlayDraft.fill_x}
                        onChange={(e) => {
                          const value = Number(e.target.value);
                          if (Number.isFinite(value)) {
                            updateOverlay('fill_x', clamp(value, -2, 2));
                          }
                        }}
                      />
                      <input
                        type="number"
                        className="nb-input"
                        style={{ width: 90 }}
                        step={0.01}
                        value={overlayDraft.fill_y}
                        onChange={(e) => {
                          const value = Number(e.target.value);
                          if (Number.isFinite(value)) {
                            updateOverlay('fill_y', clamp(value, -2, 2));
                          }
                        }}
                      />
                    </InlineRow>
                  </FormRow>
                  <FormRow title="Escala X / Y">
                    <InlineRow>
                      <input
                        type="number"
                        className="nb-input"
                        style={{ width: 90 }}
                        min={0.05}
                        max={4}
                        step={0.01}
                        value={overlayDraft.fill_sx}
                        onChange={(e) => {
                          const value = Number(e.target.value);
                          if (Number.isFinite(value)) {
                            updateOverlay('fill_sx', clamp(value, 0.05, 4));
                          }
                        }}
                      />
                      <input
                        type="number"
                        className="nb-input"
                        style={{ width: 90 }}
                        min={0.05}
                        max={4}
                        step={0.01}
                        value={overlayDraft.fill_sy}
                        onChange={(e) => {
                          const value = Number(e.target.value);
                          if (Number.isFinite(value)) {
                            updateOverlay('fill_sy', clamp(value, 0.05, 4));
                          }
                        }}
                      />
                    </InlineRow>
                  </FormRow>
                </Form>
              </TwoColGrid>
              <MetaGrid>
                <MetaItem>
                  <span className="label">Próximo anuncio</span>
                  <span className="value">
                    {data.overlay_next_in_sec === null
                      ? '—'
                      : data.overlay_next_in_sec === 0
                        ? 'ahora'
                        : `${Math.ceil(data.overlay_next_in_sec / 60)} min`}
                  </span>
                </MetaItem>
                <MetaItem>
                  <span className="label">Último anuncio</span>
                  <span className="value">{data.overlay.last_played_title || '—'}</span>
                </MetaItem>
                <MetaItem>
                  <span className="label">Capa</span>
                  <span className="value">
                    {overlayDraft.channel}-{overlayDraft.layer}
                  </span>
                </MetaItem>
              </MetaGrid>
            </Card>

            <Card>
              <CardHeader>
                <Icon icon="monitor" />
                <h2>Vista previa en pantalla y control</h2>
              </CardHeader>
              {portsChangedWarning && (
                <Notice $tone="warn">{portsChangedWarning}</Notice>
              )}
              <Form>
                <FormRow
                  title="Activar ventana"
                  changed={dirtyKeys.has('screen_enabled')}
                  tooltip="Abre una ventana local de vista previa desde CasparCG"
                >
                  <InputSwitch
                    value={draft.screen_enabled}
                    disabled={editDisabled}
                    onChange={(value) => {
                      updateField('screen_enabled', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Monitor" changed={dirtyKeys.has('screen_device')}>
                  <input
                    type="number"
                    className="nb-input"
                    min={1}
                    max={16}
                    disabled={editDisabled || !draft.screen_enabled}
                    value={draft.screen_device}
                    onChange={(e) => {
                      const val = parseInt(e.target.value, 10);
                      updateField('screen_device', Number.isFinite(val) ? val : 1);
                    }}
                    onBlur={() => {
                      updateField('screen_device', clamp(draft.screen_device, 1, 16));
                    }}
                  />
                </FormRow>
                <FormRow title="En ventana" changed={dirtyKeys.has('screen_windowed')}>
                  <InputSwitch
                    value={draft.screen_windowed}
                    disabled={editDisabled || !draft.screen_enabled}
                    onChange={(value) => {
                      updateField('screen_windowed', value);
                    }}
                  />
                </FormRow>
                <FormRow
                  title="Siempre encima"
                  changed={dirtyKeys.has('screen_always_on_top')}
                >
                  <InputSwitch
                    value={draft.screen_always_on_top}
                    disabled={editDisabled || !draft.screen_enabled}
                    onChange={(value) => {
                      updateField('screen_always_on_top', value);
                    }}
                  />
                </FormRow>
                <FormRow
                  title="Sin bordes"
                  changed={dirtyKeys.has('screen_borderless')}
                >
                  <InputSwitch
                    value={draft.screen_borderless}
                    disabled={editDisabled || !draft.screen_enabled}
                    onChange={(value) => {
                      updateField('screen_borderless', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Escalado" changed={dirtyKeys.has('screen_stretch')}>
                  <Select
                    options={toOptions(data.screen_stretches, STRETCH_LABELS)}
                    value={draft.screen_stretch}
                    disabled={editDisabled || !draft.screen_enabled}
                    onChange={(value) => {
                      if (value) {
                        updateField(
                          'screen_stretch',
                          value as CasparCGSettings['screen_stretch']
                        );
                      }
                    }}
                  />
                </FormRow>

                <FormRow
                  section="Control y red"
                  title="Puerto AMCP"
                  changed={dirtyKeys.has('amcp_port')}
                >
                  <input
                    type="number"
                    className="nb-input"
                    min={1024}
                    max={65535}
                    disabled={editDisabled}
                    value={draft.amcp_port}
                    onChange={(e) => {
                      const val = parseInt(e.target.value, 10);
                      updateField('amcp_port', Number.isFinite(val) ? val : 0);
                    }}
                    onBlur={() => {
                      updateField('amcp_port', clamp(draft.amcp_port, 1024, 65535));
                    }}
                  />
                </FormRow>
                <FormRow title="Dirección OSC" changed={dirtyKeys.has('osc_address')}>
                  <InputText
                    value={draft.osc_address}
                    disabled={editDisabled}
                    onChange={(value) => {
                      updateField('osc_address', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Puerto OSC" changed={dirtyKeys.has('osc_port')}>
                  <input
                    type="number"
                    className="nb-input"
                    min={1024}
                    max={65535}
                    disabled={editDisabled}
                    value={draft.osc_port}
                    onChange={(e) => {
                      const val = parseInt(e.target.value, 10);
                      updateField('osc_port', Number.isFinite(val) ? val : 0);
                    }}
                    onBlur={() => {
                      updateField('osc_port', clamp(draft.osc_port, 1024, 65535));
                    }}
                  />
                </FormRow>
                <FormRow
                  title="Frase lock/clear"
                  changed={dirtyKeys.has('lock_clear_phrase')}
                >
                  <InputText
                    value={draft.lock_clear_phrase}
                    disabled={editDisabled}
                    onChange={(value) => {
                      updateField('lock_clear_phrase', value);
                    }}
                  />
                </FormRow>
              </Form>
            </Card>
          </TwoColGrid>

          {/* Salida UDP / FFmpeg */}
          <Card>
            <CardHeader>
              <Icon icon="settings_input_antenna" />
              <h2>Salida UDP / FFmpeg (MPEG-TS para OBS o reemisión)</h2>
            </CardHeader>
            <TwoColGrid>
              <Form>
                <FormRow title="Activar UDP" changed={dirtyKeys.has('udp_enabled')}>
                  <InputSwitch
                    value={draft.udp_enabled}
                    disabled={editDisabled}
                    onChange={(value) => {
                      updateField('udp_enabled', value);
                    }}
                  />
                </FormRow>
                <FormRow
                  title="URL de destino"
                  changed={dirtyKeys.has('udp_path')}
                  tooltip="Ejemplo: udp://127.0.0.1:9710?pkt_size=1316 o srt://..."
                >
                  <InputText
                    value={draft.udp_path}
                    disabled={editDisabled || !draft.udp_enabled}
                    onChange={(value) => {
                      updateField('udp_path', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Códec de vídeo" changed={dirtyKeys.has('video_codec')}>
                  <Select
                    options={toOptions(data.video_codecs)}
                    value={draft.video_codec}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      if (value) updateField('video_codec', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Preset" changed={dirtyKeys.has('video_preset')}>
                  <Select
                    options={toOptions(data.video_presets)}
                    value={draft.video_preset}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      if (value) updateField('video_preset', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Tune" changed={dirtyKeys.has('video_tune')}>
                  <Select
                    options={toOptions(data.video_tunes)}
                    value={draft.video_tune}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      if (value) updateField('video_tune', value);
                    }}
                  />
                </FormRow>
              </Form>

              <Form>
                <FormRow
                  title="Bitrate de vídeo"
                  changed={dirtyKeys.has('video_bitrate')}
                  tooltip="Ejemplo: 8000k o 8M"
                >
                  <InputText
                    value={draft.video_bitrate}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      updateField('video_bitrate', value);
                    }}
                  />
                </FormRow>
                <FormRow title="GOP (keyframes)" changed={dirtyKeys.has('video_gop')}>
                  <input
                    type="number"
                    className="nb-input"
                    min={1}
                    max={600}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    value={draft.video_gop}
                    onChange={(e) => {
                      const val = parseInt(e.target.value, 10);
                      updateField('video_gop', Number.isFinite(val) ? val : 0);
                    }}
                    onBlur={() => {
                      updateField('video_gop', clamp(draft.video_gop, 1, 600));
                    }}
                  />
                </FormRow>
                <FormRow
                  title="Formato de píxel"
                  changed={dirtyKeys.has('pixel_format')}
                >
                  <Select
                    options={toOptions(data.pixel_formats)}
                    value={draft.pixel_format}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      if (value) updateField('pixel_format', value);
                    }}
                  />
                </FormRow>
                <FormRow title="Códec de audio" changed={dirtyKeys.has('audio_codec')}>
                  <Select
                    options={toOptions(data.audio_codecs)}
                    value={draft.audio_codec}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      if (value) updateField('audio_codec', value);
                    }}
                  />
                </FormRow>
                <FormRow
                  title="Bitrate de audio"
                  changed={dirtyKeys.has('audio_bitrate')}
                >
                  <InputText
                    value={draft.audio_bitrate}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      updateField('audio_bitrate', value);
                    }}
                  />
                </FormRow>
                <FormRow
                  title="Mezcla estéreo real"
                  changed={dirtyKeys.has('audio_stereo_downmix')}
                  tooltip="Usa -filter:a aformat=channel_layouts=stereo para mezclar 5.1 sin perder el canal central"
                >
                  <InputSwitch
                    value={draft.audio_stereo_downmix}
                    disabled={
                      editDisabled ||
                      !draft.udp_enabled ||
                      Boolean(draft.ffmpeg_args_override.trim())
                    }
                    onChange={(value) => {
                      updateField('audio_stereo_downmix', value);
                    }}
                  />
                </FormRow>
              </Form>
            </TwoColGrid>

            <Form>
              <FormRow
                title="Override FFmpeg (avanzado)"
                changed={dirtyKeys.has('ffmpeg_args_override')}
                tooltip="Si lo rellenas, reemplaza los parámetros de códec/bitrate/audio generados arriba"
              >
                <TextArea
                  rows={2}
                  disabled={editDisabled || !draft.udp_enabled}
                  placeholder="Déjalo vacío para usar los campos de arriba"
                  value={draft.ffmpeg_args_override}
                  onChange={(value) => {
                    updateField('ffmpeg_args_override', value);
                  }}
                />
              </FormRow>
            </Form>
          </Card>

          {/* Rutas, XML y acciones */}
          <Card>
            <CardHeader>
              <Icon icon="code" />
              <h2>Rutas y casparcg.config</h2>
              <Spacer />
              <Button
                label={showXml ? 'Ocultar XML' : 'Ver XML'}
                icon={showXml ? 'visibility_off' : 'visibility'}
                onClick={() => {
                  setShowXml((prev) => !prev);
                }}
              />
              {data.can_edit && data.managed && (
                <Button
                  label="Restaurar por defecto"
                  icon="restore"
                  disabled={editDisabled}
                  onClick={handleResetDefaults}
                />
              )}
            </CardHeader>

            {data.config_path && (
              <PathTable>
                <span className="key">Archivo</span>
                <span className="val">{data.config_path}</span>
                {Object.entries(data.paths).map(([key, value]) => (
                  <React.Fragment key={key}>
                    <span className="key">{PATH_LABELS[key] ?? key}</span>
                    <span className="val">{value}</span>
                  </React.Fragment>
                ))}
              </PathTable>
            )}

            {showXml && data.config_xml && <XmlPreview>{data.config_xml}</XmlPreview>}
          </Card>
        </PageBody>
      </ScrollBox>
    </Section>
  );
};

export default CasparCGPage;
