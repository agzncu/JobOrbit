export type AtsRule = {id:string; state:number|string; result:string; impact:string; suggestion:string; location:string; netLoss:number};
export type AtsReport = {groups:{id:string; name:string; score:number|null; status:string; rules:AtsRule[]}[];
  score:number|null; coverage:number; official:boolean; status:string; severity:string; version:string; filename:string};
export type Section = {
  name: string;
  content: string;
};

export type OcrResponse = {
  ats?: AtsReport;
  resumeId: string;
  extractedTextPreview: string;
  sections: Section[];
  assessment?: Assessment | null;
  layoutAvailable?: boolean;
};

export type Assessment = {
  overall_score: number;
  content_score: number;
  layout_score: number;
  content_reason: string;
  layout_reason: string;
  items: {name: string; score: number; reason: string}[];
  layout_weight?: number;
  ats_weight?: number;
  calibration?: {
    previous_overall_score: number;
    weighted_score: number;
    module_delta: number;
  } | null;
  revision?: {
    previous_resume_id: string;
    previous_score: number;
    fixed_issues: string[];
    same_resume: boolean;
    material_regression: boolean;
    module_progress?: {name: string; previous_score: number; improvements: string[]}[] | null;
  } | null;
};

export type SavedVersion = {
  resumeId: string;
  folder: string;
  filename: string;
  detectedAt: string;
  savedAt: string;
  overallScore: number | null;
};

export type VersionDiff = {
  changed: boolean;
  lines: {kind: "equal" | "added" | "removed"; text: string}[];
};

export type SuggestionsItem = {
  name: string;
  issues: string[];
  recommendations: string[];
  rewrite_example?: string;
  overview?: string | null;
};

export type SuggestionsResponse = {
  resumeId: string;
  overall_summary: string;
  overall_evaluation?: {strengths: string[]; weaknesses: string[]} | null;
  guidance_version?: number;
  items: SuggestionsItem[];
};


export type ResumeRecord = OcrResponse & { filename: string; extractedText: string; suggestions: Omit<SuggestionsResponse, "resumeId"> | null; };
export type Availability = {writable: boolean; modelReady: boolean};
