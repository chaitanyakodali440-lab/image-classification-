import React, { useState, useRef } from 'react';
import {
  UploadCloud,
  FileCheck,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  RefreshCw,
  Sparkles,
  Download,
  FolderArchive,
  Layers,
  FileSpreadsheet,
  X,
  Trash2,
  FolderOpen,
  ArrowRight
} from 'lucide-react';
import api from '../services/api';

const MAX_IMAGES = 10;

export default function BulkClassify() {
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [confidenceThreshold, setConfidenceThreshold] = useState(30);
  const fileInputRef = useRef(null);

  const handleFilesSelect = (files) => {
    if (!files || files.length === 0) return;

    setError(null);
    const validFiles = [];
    const validTypes = ['image/jpeg', 'image/png', 'image/jpg', 'image/webp'];

    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      if (!validTypes.includes(file.type)) {
        setError(`"${file.name}" has an unsupported format. Use JPG, PNG, or WEBP.`);
        continue;
      }
      if (file.size > 15 * 1024 * 1024) {
        setError(`"${file.name}" exceeds the 15MB file size limit.`);
        continue;
      }
      validFiles.push(file);
    }

    setSelectedFiles((prev) => {
      const combined = [...prev, ...validFiles];
      if (combined.length > MAX_IMAGES) {
        setError(`Maximum limit is ${MAX_IMAGES} images. Only the first ${MAX_IMAGES} have been selected.`);
        return combined.slice(0, MAX_IMAGES);
      }
      return combined;
    });
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files) {
      handleFilesSelect(Array.from(e.dataTransfer.files));
    }
  };

  const removeFile = (index) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleClearAll = () => {
    setSelectedFiles([]);
    setResult(null);
    setError(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleStartClassification = async () => {
    if (selectedFiles.length === 0) return;

    setLoading(true);
    setError(null);

    try {
      const data = await api.classifyBulk(selectedFiles, null, confidenceThreshold);
      if (data.success) {
        setResult(data);
      } else {
        setError(data.message || 'Bulk classification failed.');
      }
    } catch (err) {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.error ||
        err.message ||
        'Inference server error during batch processing.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadZip = () => {
    if (!result?.session_id) return;
    api.downloadZip(result.session_id);
  };

  const handleDownloadReport = () => {
    if (!result?.session_id) return;
    api.downloadReport(result.session_id);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
      {/* Header */}
      <div className="text-center max-w-3xl mx-auto space-y-2">
        <div className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full bg-brand-100 text-brand-700 text-xs font-semibold uppercase tracking-wider">
          <Layers className="w-3.5 h-3.5" />
          <span>Automated Batch Organization</span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-extrabold text-navy-950">
          Bulk Image Classification & Segregation
        </h1>
        <p className="text-slate-600 text-sm sm:text-base">
          Upload up to 10 images at once. The AI will classify each item individually, segregate them automatically by category, and generate downloadable ZIP folders and CSV reports.
        </p>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-start space-x-3 shadow-sm animate-fadeIn">
          <AlertCircle className="w-5 h-5 text-rose-600 mt-0.5 flex-shrink-0" />
          <div className="flex-1 text-sm font-medium">{error}</div>
          <button onClick={() => setError(null)} className="text-rose-500 hover:text-rose-700">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Upload & Selection View */}
      {!result ? (
        <div className="space-y-6">
          {/* Drag & Drop Box */}
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`bg-white border-2 border-dashed rounded-2xl p-8 sm:p-12 text-center cursor-pointer transition-all duration-200 flex flex-col items-center justify-center space-y-4 shadow-sm ${
              isDragging
                ? 'border-brand-500 bg-brand-50/60 scale-[0.99]'
                : 'border-slate-300 hover:border-brand-400 hover:bg-slate-50/60'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept="image/png, image/jpeg, image/jpg, image/webp"
              className="hidden"
              onChange={(e) => handleFilesSelect(Array.from(e.target.files || []))}
            />
            <div className="w-16 h-16 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center shadow-sm">
              <UploadCloud className="w-8 h-8" />
            </div>
            <div className="space-y-1">
              <p className="text-base font-semibold text-navy-950">
                Drag &amp; drop multiple images here, or <span className="text-brand-600 underline">browse files</span>
              </p>
              <p className="text-xs text-slate-500">
                Supports JPG, JPEG, PNG, WEBP (Max 10 images per batch, up to 15MB each)
              </p>
            </div>
          </div>

          {/* Controls & Threshold */}
          <div className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-4">
            <div className="flex items-center space-x-3 text-sm">
              <span className="font-semibold text-navy-950">Batch Queue:</span>
              <span className={`px-3 py-1 rounded-full text-xs font-bold ${
                selectedFiles.length === MAX_IMAGES
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-brand-50 text-brand-700'
              }`}>
                {selectedFiles.length} / {MAX_IMAGES} selected
              </span>
            </div>

            <div className="flex items-center space-x-3 w-full sm:w-auto">
              <label className="text-xs font-semibold text-slate-600 whitespace-nowrap">
                Confidence Threshold: {confidenceThreshold}%
              </label>
              <input
                type="range"
                min="10"
                max="80"
                step="5"
                value={confidenceThreshold}
                onChange={(e) => setConfidenceThreshold(Number(e.target.value))}
                className="w-32 accent-brand-600 cursor-pointer"
              />
            </div>
          </div>

          {/* Preview Grid */}
          {selectedFiles.length > 0 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-bold text-navy-950 flex items-center space-x-2">
                  <FileCheck className="w-5 h-5 text-brand-600" />
                  <span>Images Ready for Processing</span>
                </h3>
                <button
                  onClick={handleClearAll}
                  className="text-xs font-semibold text-rose-600 hover:text-rose-700 flex items-center space-x-1"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Clear All</span>
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
                {selectedFiles.map((file, idx) => {
                  const previewUrl = URL.createObjectURL(file);
                  return (
                    <div
                      key={idx}
                      className="bg-white rounded-xl border border-slate-200 p-2 shadow-sm relative group overflow-hidden"
                    >
                      <button
                        onClick={() => removeFile(idx)}
                        className="absolute top-3 right-3 w-6 h-6 rounded-full bg-slate-900/80 text-white flex items-center justify-center hover:bg-rose-600 transition z-10"
                        title="Remove image"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                      <div className="aspect-square bg-slate-100 rounded-lg overflow-hidden flex items-center justify-center">
                        <img
                          src={previewUrl}
                          alt={file.name}
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                        />
                      </div>
                      <div className="mt-2 text-xs truncate font-medium text-slate-700" title={file.name}>
                        {file.name}
                      </div>
                      <div className="text-[10px] text-slate-400">
                        {(file.size / (1024 * 1024)).toFixed(2)} MB
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Action Button */}
              <div className="pt-4">
                <button
                  onClick={handleStartClassification}
                  disabled={loading || selectedFiles.length === 0}
                  className="w-full py-4 rounded-xl bg-brand-600 hover:bg-brand-500 text-white font-bold text-base shadow-lg hover:shadow-xl disabled:opacity-60 transition duration-150 flex items-center justify-center space-x-2"
                >
                  {loading ? (
                    <>
                      <RefreshCw className="w-5 h-5 animate-spin" />
                      <span>Classifying {selectedFiles.length} Images Simultaneously...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-5 h-5" />
                      <span>Start Batch Classification ({selectedFiles.length} Images)</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Results View */
        <div className="space-y-8 animate-fadeIn">
          {/* Summary KPI Strip */}
          <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-sm space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-brand-600">Batch Completed</span>
                <h2 className="text-2xl font-extrabold text-navy-950">Classification &amp; Segregation Summary</h2>
              </div>
              <div className="flex items-center gap-3">
                <button
                  onClick={handleDownloadZip}
                  className="inline-flex items-center space-x-1.5 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs shadow-sm transition"
                >
                  <FolderArchive className="w-4 h-4" />
                  <span>Download Segregated ZIP</span>
                </button>
                <button
                  onClick={handleDownloadReport}
                  className="inline-flex items-center space-x-1.5 px-4 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-500 text-white font-semibold text-xs shadow-sm transition"
                >
                  <FileSpreadsheet className="w-4 h-4" />
                  <span>Download CSV Report</span>
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 text-center">
                <div className="text-xs font-bold text-slate-500 uppercase">Total Uploaded</div>
                <div className="text-2xl font-extrabold text-navy-950">{result.total}</div>
              </div>
              <div className="bg-emerald-50 p-4 rounded-xl border border-emerald-200 text-center">
                <div className="text-xs font-bold text-emerald-700 uppercase flex items-center justify-center space-x-1">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  <span>Successful</span>
                </div>
                <div className="text-2xl font-extrabold text-emerald-700">{result.successful}</div>
              </div>
              <div className="bg-amber-50 p-4 rounded-xl border border-amber-200 text-center">
                <div className="text-xs font-bold text-amber-700 uppercase flex items-center justify-center space-x-1">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  <span>Uncertain</span>
                </div>
                <div className="text-2xl font-extrabold text-amber-700">{result.uncertain}</div>
              </div>
              <div className="bg-rose-50 p-4 rounded-xl border border-rose-200 text-center">
                <div className="text-xs font-bold text-rose-700 uppercase flex items-center justify-center space-x-1">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>Failed</span>
                </div>
                <div className="text-2xl font-extrabold text-rose-700">{result.failed}</div>
              </div>
            </div>
          </div>

          {/* Auto-Segregated Category Folders */}
          <div className="space-y-4">
            <h3 className="text-lg font-bold text-navy-950 flex items-center space-x-2">
              <FolderOpen className="w-5 h-5 text-brand-600" />
              <span>Automatically Segregated Folders</span>
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {Object.entries(result.categories || {}).map(([category, items]) => (
                <div
                  key={category}
                  className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-sm space-y-3"
                >
                  <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                    <div className="flex items-center space-x-2">
                      <div className="w-8 h-8 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center font-bold">
                        📁
                      </div>
                      <span className="font-bold text-navy-950 text-base">{category}</span>
                    </div>
                    <span className="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 text-xs font-bold">
                      {items.length} {items.length === 1 ? 'image' : 'images'}
                    </span>
                  </div>

                  <ul className="divide-y divide-slate-100 text-xs text-slate-600 max-h-48 overflow-y-auto">
                    {items.map((item, idx) => (
                      <li key={idx} className="py-2 flex items-center justify-between">
                        <span className="truncate max-w-[180px] font-mono">{item.filename}</span>
                        <span className="font-semibold text-brand-600">{item.confidence.toFixed(1)}%</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>

          {/* Detailed Image Results Table */}
          <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-sm space-y-4">
            <h3 className="text-base font-bold text-navy-950">Individual Classification Log</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-600">
                <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-bold border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">#</th>
                    <th className="px-4 py-3">Filename</th>
                    <th className="px-4 py-3">Predicted Category</th>
                    <th className="px-4 py-3">Folder Assigned</th>
                    <th className="px-4 py-3">Confidence</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.results.map((item, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/50">
                      <td className="px-4 py-3 font-mono text-xs">{idx + 1}</td>
                      <td className="px-4 py-3 font-mono text-xs font-medium text-slate-900 truncate max-w-[200px]">
                        {item.filename}
                      </td>
                      <td className="px-4 py-3 font-semibold text-slate-800">{item.predicted_category}</td>
                      <td className="px-4 py-3">
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-800">
                          📁 {item.image_category}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs font-bold text-brand-600">
                        {item.confidence_score.toFixed(1)}%
                      </td>
                      <td className="px-4 py-3">
                        {item.status === 'success' && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                            Success
                          </span>
                        )}
                        {item.status === 'uncertain' && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
                            Uncertain
                          </span>
                        )}
                        {item.status === 'failed' && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-800">
                            Failed
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400 font-mono">
                        {item.processing_time ? `${item.processing_time}s` : '-'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Reset / Actions */}
          <div className="flex justify-center pt-4">
            <button
              onClick={handleClearAll}
              className="px-8 py-3.5 rounded-xl bg-brand-600 hover:bg-brand-500 text-white font-semibold text-sm shadow-md transition flex items-center space-x-2"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Classify Another Batch</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
