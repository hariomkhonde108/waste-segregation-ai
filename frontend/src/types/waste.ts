export interface BinInfo {
  name: string;
  color: string;
  hex: string;
}

export interface TopPrediction {
  category: string;
  category_label: string;
  confidence: number;
  is_hazardous: boolean;
}

export interface PredictResponse {
  category: string;
  category_label: string;
  confidence: number;
  is_unsure: boolean;
  message: string;
  bin: BinInfo;
  steps: string[];
  warning: string | null;
  hazardous_warning: boolean;
  hazardous_caution_message: string | null;
  hazardous_categories_in_top3: string[];
  top_predictions: TopPrediction[];
  region: string;
  region_name: string;
  model: {
    backend: string;
    model_id: string;
    inference_ms: number;
  };
  privacy: {
    exif_stripped: boolean;
    image_stored: boolean;
  };
}

export interface RegionOption {
  id: string;
  name: string;
  description: string;
}

export interface RegionsResponse {
  default_region: string;
  regions: RegionOption[];
}

export interface HealthResponse {
  status: string;
  model_loaded: boolean;
  active_backend: string;
  model_id: string;
  default_region: string;
  supported_regions: string[];
}

export type ApiErrorKind =
  | 'network'
  | 'validation'
  | 'payload_too_large'
  | 'unsupported_media'
  | 'model_loading'
  | 'bad_request'
  | 'server';

export const DEFAULT_REGION_ID = 'india';

export const FALLBACK_REGIONS: RegionOption[] = [
  {
    id: 'india',
    name: 'India (Swachh Bharat)',
    description: 'Green wet waste, Blue dry recyclables, Red/Black domestic hazardous',
  },
  {
    id: 'eu',
    name: 'European Union',
    description: 'Blue paper, Yellow plastic/metal, Green glass, Brown bio, Grey residual',
  },
  {
    id: 'us',
    name: 'United States',
    description: 'Blue recycling, Green organics, Black/Grey landfill, Special hazardous drop-off',
  },
];
