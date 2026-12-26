export interface CasparCGSettings {
  video_mode: string;
  ndi_enabled: boolean;
  ndi_name: string;
  ndi_allow_fields: boolean;
  udp_enabled: boolean;
  udp_path: string;
  video_codec: string;
  video_preset: string;
  video_tune: string;
  video_bitrate: string;
  video_gop: number;
  pixel_format: string;
  audio_codec: string;
  audio_bitrate: string;
  audio_stereo_downmix: boolean;
  ffmpeg_args_override: string;
  screen_enabled: boolean;
  screen_windowed: boolean;
  screen_always_on_top: boolean;
  screen_borderless: boolean;
  screen_stretch: 'none' | 'fill' | 'uniform' | 'uniform_to_fill';
  screen_device: number;
  amcp_port: number;
  osc_address: string;
  osc_port: number;
  lock_clear_phrase: string;
}

export interface CasparCGFill {
  x: number;
  y: number;
  sx: number;
  sy: number;
}

export interface CasparCGMixerState {
  channel: number;
  layer: number;
  volume: number;
  opacity: number;
  brightness: number;
  contrast: number;
  saturation: number;
  fill: CasparCGFill;
}

export interface CasparCGChannelSummary {
  id: number;
  name: string;
  fps: number;
  caspar_host: string;
  caspar_port: number;
  caspar_channel: number;
  caspar_feed_layer: number;
}

export interface CasparCGChannelInfo {
  video_mode?: string;
  framerate?: string;
  layers?: Array<{ layer: string; foreground: string }>;
}

export interface CasparCGResponse {
  settings: CasparCGSettings;
  defaults: CasparCGSettings;
  video_modes: string[];
  video_codecs: string[];
  video_presets: string[];
  video_tunes: string[];
  pixel_formats: string[];
  audio_codecs: string[];
  screen_stretches: string[];
  managed: boolean;
  supervisor_status: string;
  caspar_error: string | null;
  ndi_available: boolean;
  reachable: boolean;
  version: string | null;
  channel_info: CasparCGChannelInfo;
  mixer: CasparCGMixerState;
  amcp_error: string | null;
  paths: Record<string, string>;
  config_path: string | null;
  config_xml: string;
  channels: CasparCGChannelSummary[];
  can_edit: boolean;
  can_control_mixer: boolean;
  message: string | null;
  restart_triggered: boolean;
}
