import React, { useState, useRef } from 'react';
import {
  UploadCloud,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  Clock,
  Sparkles,
  Layers,
  FileCheck,
  X,
  Car,
  Bike,
  User,
  FileText,
  HelpCircle,
  Info,
  Dog,
  Cat,
  Bird,
  Flower2,
  Utensils,
  Laptop
} from 'lucide-react';
import api from '../services/api';

/* ─── category meta-data ──────────────────────────────────────────── */
const CATEGORY_META = {
  Car: {
    icon: Car,
    badge: 'bg-emerald-600',
    ring: 'border-emerald-200',
    bg: 'from-emerald-50 to-teal-50/50',
    text: 'text-emerald-700',
    emoji: '🚗',
    desc: 'Car / Automobile detected',
  },
  Bike: {
    icon: Bike,
    badge: 'bg-orange-500',
    ring: 'border-orange-200',
    bg: 'from-orange-50 to-amber-50/50',
    text: 'text-orange-700',
    emoji: '🏍️',
    desc: 'Bicycle / Motorcycle detected',
  },
  Human: {
    icon: User,
    badge: 'bg-violet-600',
    ring: 'border-violet-200',
    bg: 'from-violet-50 to-purple-50/50',
    text: 'text-violet-700',
    emoji: '👤',
    desc: 'Human / Person detected',
  },
  Document: {
    icon: FileText,
    badge: 'bg-sky-600',
    ring: 'border-sky-200',
    bg: 'from-sky-50 to-cyan-50/50',
    text: 'text-sky-700',
    emoji: '📄',
    desc: 'Document detected',
  },
  Marksheet: {
    icon: FileText,
    badge: 'bg-brand-600',
    ring: 'border-brand-200',
    bg: 'from-brand-50 to-sky-50/50',
    text: 'text-brand-700',
    emoji: '📄',
    desc: 'Academic document / Marksheet identified',
  },
  Dog: {
    icon: Dog,
    badge: 'bg-amber-600',
    ring: 'border-amber-200',
    bg: 'from-amber-50 to-yellow-50/50',
    text: 'text-amber-700',
    emoji: '🐕',
    desc: 'Canine / Dog detected',
  },
  Cat: {
    icon: Cat,
    badge: 'bg-rose-500',
    ring: 'border-rose-200',
    bg: 'from-rose-50 to-pink-50/50',
    text: 'text-rose-700',
    emoji: '🐱',
    desc: 'Feline / Cat detected',
  },
  Bird: {
    icon: Bird,
    badge: 'bg-sky-600',
    ring: 'border-sky-200',
    bg: 'from-sky-50 to-cyan-50/50',
    text: 'text-sky-700',
    emoji: '🦅',
    desc: 'Bird detected',
  },
  Flower: {
    icon: Flower2,
    badge: 'bg-pink-600',
    ring: 'border-pink-200',
    bg: 'from-pink-50 to-rose-50/50',
    text: 'text-pink-700',
    emoji: '🌸',
    desc: 'Flower / Floral subject detected',
  },
  Food: {
    icon: Utensils,
    badge: 'bg-orange-600',
    ring: 'border-orange-200',
    bg: 'from-orange-50 to-red-50/50',
    text: 'text-orange-700',
    emoji: '🍕',
    desc: 'Food / Culinary item detected',
  },
  Electronics: {
    icon: Laptop,
    badge: 'bg-indigo-600',
    ring: 'border-indigo-200',
    bg: 'from-indigo-50 to-blue-50/50',
    text: 'text-indigo-700',
    emoji: '💻',
    desc: 'Technology / Device detected',
  },
  Animal: {
    icon: Sparkles,
    badge: 'bg-amber-600',
    ring: 'border-amber-200',
    bg: 'from-amber-50 to-lime-50/50',
    text: 'text-amber-700',
    emoji: '🐾',
    desc: 'Animal / Wildlife detected',
  },
  Waterfall: {
    icon: Sparkles,
    badge: 'bg-cyan-600',
    ring: 'border-cyan-200',
    bg: 'from-cyan-50 to-teal-50/50',
    text: 'text-cyan-700',
    emoji: '🌊',
    desc: 'Waterfall / Scenic water detected',
  },
  Mountain: {
    icon: Sparkles,
    badge: 'bg-slate-700',
    ring: 'border-slate-200',
    bg: 'from-slate-50 to-sky-50/50',
    text: 'text-slate-700',
    emoji: '⛰️',
    desc: 'Mountain / Landscape detected',
  },
  Nature: {
    icon: Sparkles,
    badge: 'bg-emerald-600',
    ring: 'border-emerald-200',
    bg: 'from-emerald-50 to-green-50/50',
    text: 'text-emerald-700',
    emoji: '🌿',
    desc: 'Nature / Scenery detected',
  },
  Building: {
    icon: Sparkles,
    badge: 'bg-indigo-600',
    ring: 'border-indigo-200',
    bg: 'from-indigo-50 to-slate-50/50',
    text: 'text-indigo-700',
    emoji: '🏛️',
    desc: 'Building / Architecture detected',
  },
  Airplane: {
    icon: Sparkles,
    badge: 'bg-sky-600',
    ring: 'border-sky-200',
    bg: 'from-sky-50 to-blue-50/50',
    text: 'text-sky-700',
    emoji: '✈️',
    desc: 'Aircraft / Airplane detected',
  },
  Boat: {
    icon: Sparkles,
    badge: 'bg-blue-600',
    ring: 'border-blue-200',
    bg: 'from-blue-50 to-cyan-50/50',
    text: 'text-blue-700',
    emoji: '⛵',
    desc: 'Boat / Watercraft detected',
  },
  Sports: {
    icon: Sparkles,
    badge: 'bg-orange-600',
    ring: 'border-orange-200',
    bg: 'from-orange-50 to-amber-50/50',
    text: 'text-orange-700',
    emoji: '⚽',
    desc: 'Sports activity detected',
  },
};

function getCategoryMeta(category) {
  if (!category) {
    return {
      icon: Sparkles,
      badge: 'bg-brand-600',
      ring: 'border-brand-200',
      bg: 'from-brand-50 to-sky-50/50',
      text: 'text-brand-700',
      emoji: '✨',
      desc: 'Identified object',
    };
  }

  const key = Object.keys(CATEGORY_META).find(
    (k) => category.toLowerCase().includes(k.toLowerCase())
  );
  if (key) return CATEGORY_META[key];

  return {
    icon: Sparkles,
    badge: 'bg-brand-600',
    ring: 'border-brand-200',
    bg: 'from-brand-50 to-indigo-50/50',
    text: 'text-brand-700',
    emoji: '🔍',
    desc: `${category} identified`,
  };
}

export default function Classify() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const fileInputRef = useRef(null);

  const displayPredictions = result?.top_predictions || [];
  // Always use image_category for icon/style; strip "Uncertain - " prefix if present
  const rawCategory = result?.image_category || result?.predicted_category || '';
  const cleanCategory = rawCategory.replace(/^Uncertain\s*-\s*/i, '').trim();
  const catMeta = getCategoryMeta(cleanCategory);
  // Display label: use predicted_category but strip "Uncertain - " prefix to show actual thing
  const displayLabel = (result?.predicted_category || '').replace(/^Uncertain\s*-\s*/i, '').trim() || cleanCategory;

  const handleFileSelect = (file) => {
    if (!file) return;
    const validTypes = ['image/jpeg', 'image/png', 'image/jpg', 'image/webp'];
    if (!validTypes.includes(file.type)) {
      setError('Unsupported file type. Please upload a JPG, JPEG, PNG, or WEBP image.');
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      setError('File size exceeds 15 MB limit. Please choose a smaller image.');
      return;
    }
    setError(null);
    setResult(null);
    setSelectedFile(file);
    const reader = new FileReader();
    reader.onloadend = () => setPreviewUrl(reader.result);
    reader.readAsDataURL(file);
  };

  const handleDragOver  = (e) => { e.preventDefault(); setIsDragging(true); };
  const handleDragLeave = (e) => { e.preventDefault(); setIsDragging(false); };
  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files?.[0]) handleFileSelect(e.dataTransfer.files[0]);
  };

  const handleClassify = async () => {
    if (!selectedFile) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.classifyImage(selectedFile, () => {});
      if (data.success) {
        setResult(data);
      } else {
        setError(data.message || 'Image classification failed.');
      }
    } catch (err) {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.error ||
        err.message ||
        'Inference server error. Please ensure the backend is running.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setSelectedFile(null);
    setPreviewUrl(null);
    setResult(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
      {/* Header */}
      <div className="text-center max-w-2xl mx-auto space-y-2">
        <div className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-brand-100 text-brand-700 text-xs font-semibold uppercase tracking-wider">
          <Sparkles className="w-3.5 h-3.5" />
          <span>Universal AI Visual Recognition</span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-extrabold text-navy-950">
          Identify Any Image
        </h1>
        <p className="text-slate-600 text-sm sm:text-base">
          Upload any picture to instantly discover what it is — whether it’s an animal, vehicle, document, flower, person, food, gadget, or everyday object.
        </p>

      </div>

      {/* Error */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-start space-x-3 shadow-sm animate-fadeIn">
          <AlertCircle className="w-5 h-5 text-rose-600 mt-0.5 flex-shrink-0" />
          <div className="flex-1 text-sm">
            <span className="font-semibold">Error: </span>{error}
          </div>
          <button onClick={() => setError(null)} className="text-rose-500 hover:text-rose-700">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Upload Zone */}
      {!result ? (
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200/90 overflow-hidden p-6 sm:p-10">
          {!previewUrl ? (
            <div
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`border-2 border-dashed rounded-2xl p-10 sm:p-16 text-center cursor-pointer transition-all duration-200 flex flex-col items-center justify-center space-y-4 ${
                isDragging
                  ? 'border-brand-500 bg-brand-50/60 scale-[0.99]'
                  : 'border-slate-300 hover:border-brand-400 hover:bg-slate-50/60'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/png, image/jpeg, image/jpg, image/webp"
                className="hidden"
                onChange={(e) => handleFileSelect(e.target.files?.[0])}
              />
              <div className="w-16 h-16 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center shadow-sm">
                <UploadCloud className="w-8 h-8" />
              </div>
              <div className="space-y-1">
                <p className="text-base font-semibold text-navy-950">
                  Drag &amp; drop any image here, or{' '}
                  <span className="text-brand-600 underline">browse files</span>
                </p>
                <p className="text-xs text-slate-500">Supports JPG, JPEG, PNG, WEBP (up to 15 MB)</p>
              </div>
            </div>
          ) : (
            <div className="space-y-6">
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div className="flex items-center space-x-2 text-sm text-slate-700 font-medium">
                  <FileCheck className="w-4 h-4 text-emerald-500" />
                  <span className="truncate max-w-xs sm:max-w-md">{selectedFile?.name}</span>
                  <span className="text-slate-400 text-xs">
                    ({(selectedFile?.size / (1024 * 1024)).toFixed(2)} MB)
                  </span>
                </div>
                <button
                  onClick={handleReset}
                  className="text-xs text-slate-500 hover:text-rose-600 flex items-center space-x-1 transition"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Choose Different</span>
                </button>
              </div>

              <div className="relative rounded-2xl overflow-hidden bg-slate-900 border border-slate-800 flex items-center justify-center max-h-[420px] shadow-inner">
                <img
                  src={previewUrl}
                  alt="Selected preview"
                  className="max-h-[420px] w-auto object-contain mx-auto"
                />
              </div>

              {loading && (
                <div className="space-y-2">
                  <div className="flex justify-between text-xs font-semibold text-slate-600">
                    <span className="flex items-center">
                      <RefreshCw className="w-3.5 h-3.5 mr-1.5 animate-spin text-brand-600" />
                      Analyzing and identifying image with AI...
                    </span>
                    <span>Processing</span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div className="h-full bg-gradient-to-r from-brand-600 to-cyan-400 rounded-full animate-pulse w-full" />
                  </div>
                </div>
              )}

              <div className="flex flex-col sm:flex-row gap-4 pt-2">
                <button
                  onClick={handleClassify}
                  disabled={loading}
                  className="flex-1 py-3.5 px-6 rounded-xl bg-brand-600 hover:bg-brand-500 text-white font-semibold text-sm shadow-md hover:shadow-lg disabled:opacity-60 transition duration-150 flex items-center justify-center space-x-2"
                >
                  {loading ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      <span>Identifying...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-4 h-4" />
                      <span>Identify Image</span>
                    </>
                  )}
                </button>
                <button
                  onClick={handleReset}
                  disabled={loading}
                  className="py-3.5 px-6 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-sm transition duration-150"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Results View */
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200/90 overflow-hidden p-6 sm:p-8 animate-fadeIn">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
            {/* Left: Image preview */}
            <div className="lg:col-span-5 space-y-4">
              <div className="relative rounded-2xl overflow-hidden bg-slate-900 border border-slate-800 flex items-center justify-center shadow-md">
                <img
                  src={previewUrl}
                  alt={result.predicted_category}
                  className="w-full max-h-[380px] object-contain"
                />
              </div>
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600 flex items-center justify-between">
                <span className="font-mono truncate max-w-[200px]">{result.filename}</span>
                <span className="flex items-center text-slate-500">
                  <Clock className="w-3.5 h-3.5 mr-1" />
                  Latency: {result.processing_time}s
                </span>
              </div>
              <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-500 flex items-center space-x-2">
                <Info className="w-4 h-4 text-brand-600 flex-shrink-0" />
                <span>
                  Engine: {result.detection_mode === 'gemini_vision'
                    ? 'Gemini 2.0 Flash (Universal Vision AI)'
                    : result.detection_mode === 'document_classification' || result.detection_mode === 'document_analysis'
                    ? 'Tabular Document Analyzer'
                    : result.detection_mode === 'object_detection'
                    ? 'OWL-ViT Object Detection'
                    : result.detection_mode === 'clip_zero_shot'
                    ? 'CLIP Universal Zero-Shot Vision AI'
                    : 'MobileNetV2 (1,000 ImageNet Classes)'}
                </span>
              </div>
            </div>

            {/* Right: Identification Breakdown */}
            <div className="lg:col-span-7 space-y-6">
              {/* Primary Category Banner */}
              <div className={`p-6 rounded-2xl bg-gradient-to-br ${catMeta.bg} border ${catMeta.ring} shadow-sm space-y-3`}>
                <div className="flex items-center justify-between">
                  <span className={`text-xs font-bold uppercase tracking-wider ${catMeta.text} flex items-center space-x-1.5`}>
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                    <span>Identified As</span>
                  </span>
                  <span className={`px-3 py-1 rounded-full ${catMeta.badge} text-white text-xs font-bold shadow-sm`}>
                    {result.confidence_score.toFixed(1)}% Confidence
                  </span>
                </div>

                <div className="flex items-center space-x-3">
                  <div className="text-3xl">{catMeta.emoji}</div>
                  <div>
                    <h2 className="text-2xl sm:text-3xl font-extrabold text-navy-950 tracking-tight capitalize leading-tight">
                      {displayLabel}
                    </h2>
                    <span className="inline-block mt-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-white/80 text-slate-700 border border-slate-200">
                      Category Folder: 📁 {cleanCategory || result.image_category}
                    </span>
                    {result.status === 'uncertain' && (
                      <span className="ml-2 inline-block px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-700 border border-amber-200">
                        ⚠️ Low confidence
                      </span>
                    )}
                  </div>
                </div>

                {result.description && (
                  <p className="text-sm text-slate-700 bg-white/70 rounded-xl p-3 border border-white/90">
                    {result.description}
                  </p>
                )}
              </div>

              {/* Predictions Breakdown */}
              <div className="space-y-3">
                <h3 className="text-sm font-bold text-slate-800 flex items-center space-x-1.5">
                  <Layers className="w-4 h-4 text-brand-600" />
                  <span>Top Candidate Matches</span>
                </h3>

                <div className="space-y-3">
                  {displayPredictions.map((pred, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 hover:border-slate-300 transition duration-150 space-y-2"
                    >
                      <div className="flex items-center justify-between text-sm">
                        <div className="flex items-center space-x-2 font-semibold text-navy-950">
                          <span className="w-6 h-6 rounded-full bg-slate-200 text-slate-700 text-xs flex items-center justify-center font-bold">
                            #{pred.rank}
                          </span>
                          <span>{pred.label}</span>
                        </div>
                        <span className="font-mono text-xs font-bold text-slate-700">
                          {pred.confidence.toFixed(1)}%
                        </span>
                      </div>
                      <div className="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${
                            idx === 0
                              ? catMeta.badge
                              : idx === 1
                              ? 'bg-sky-500'
                              : 'bg-slate-400'
                          }`}
                          style={{ width: `${Math.max(pred.confidence, 4)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Actions */}
              <div className="flex flex-col sm:flex-row items-center gap-3 pt-4 border-t border-slate-100">
                <button
                  onClick={handleReset}
                  className="w-full sm:w-auto flex-1 py-3 px-6 rounded-xl bg-brand-600 hover:bg-brand-500 text-white font-semibold text-sm shadow transition duration-150 flex items-center justify-center space-x-2"
                >
                  <RefreshCw className="w-4 h-4" />
                  <span>Classify Another Image</span>
                </button>
                <a
                  href="/history"
                  className="w-full sm:w-auto py-3 px-6 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-sm transition duration-150 text-center"
                >
                  View in History
                </a>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
