// Asimon utility functions
const AsimonUtils = {

  formatTime(ts) { if (!ts) return ''; return new Date(ts).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',second:'2-digit'}); },

  formatDate(ts) { if (!ts) return ''; const d = new Date(ts); return d.toLocaleDateString([],{year:'numeric',month:'short',day:'numeric'}) + ' ' + d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}); },

  formatTimelineDate(ts) { if (!ts) return ''; return new Date(ts).toLocaleDateString([],{year:'numeric',month:'short',day:'numeric'}); },

  formatDurationMs(ms) {
    const totalSeconds = Math.max(0, Math.round(ms / 1000));
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    if (hours > 0) return `${hours}h ${minutes}m`;
    if (minutes > 0) return `${minutes}m ${seconds}s`;
    return `${seconds}s`;
  },

  escapeHtml(text) {
    return String(text ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  },

  renderMarkdown(markdown) {
    const lines = String(markdown || '').split(/\r?\n/);
    const html = [];
    let inCode = false;
    for (const rawLine of lines) {
      if (/^```/.test(rawLine.trim())) {
        html.push(inCode ? '</code></pre>' : '<pre style="overflow:auto;border:1px solid #e2e8f0;border-radius:10px;background:#0f172a;color:#f8fafc;padding:10px;font-size:12px;line-height:1.6"><code>');
        inCode = !inCode;
        continue;
      }
      if (inCode) {
        html.push(this.escapeHtml(rawLine) + '\n');
        continue;
      }
      const line = rawLine.trim();
      if (!line) {
        html.push('<div style="height:8px"></div>');
      } else if (line.startsWith('### ')) {
        html.push(`<h3 style="margin:14px 0 6px;font-size:14px;font-weight:700;color:#0f172a">${this.escapeHtml(line.slice(4))}</h3>`);
      } else if (line.startsWith('## ')) {
        html.push(`<h2 style="margin:0 0 10px;font-size:16px;font-weight:800;color:#0f172a">${this.escapeHtml(line.slice(3))}</h2>`);
      } else if (/^[-*]\s+/.test(line)) {
        html.push(`<div style="display:flex;gap:8px;margin:4px 0"><span style="color:#64748b">-</span><span>${this.inlineMarkdown(line.replace(/^[-*]\s+/, ''))}</span></div>`);
      } else {
        html.push(`<p style="margin:6px 0">${this.inlineMarkdown(line)}</p>`);
      }
    }
    if (inCode) html.push('</code></pre>');
    return html.join('');
  },

  inlineMarkdown(text) {
    return this.escapeHtml(text)
      .replace(/`([^`]+)`/g, '<code style="border:1px solid #e2e8f0;border-radius:6px;background:#f8fafc;padding:1px 5px;font-size:12px;color:#0f172a">$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong style="font-weight:700;color:#0f172a">$1</strong>');
  },

  cloneData(value) {
    try {
      return JSON.parse(JSON.stringify(value));
    } catch (error) {
      if (typeof structuredClone === 'function') return structuredClone(value);
      throw error;
    }
  },

  hostFromUrl(value) {
    try { return new URL(value).host; } catch { return value; }
  },

  parseAllowedHosts(value) {
    const items = Array.isArray(value)
      ? value.map(item => typeof item === 'string' ? item : item?.value)
      : String(value || '').split(/[\n,]/);
    return items
      .map(item => String(item || '').trim().toLowerCase())
      .filter(Boolean);
  },

  formatAllowedHosts(hosts) {
    return Array.isArray(hosts) && hosts.length ? hosts.join(', ') : 'target host';
  },

  countLabel(count, key) {
    return this.language === 'zh' ? `${count} ${this.t(key)}` : `${count} ${this.t(key)}`;
  },

  actorName() {
    return this.localPrefs.actor_name.trim() || 'Human';
  },

  actorDisplayName() {
    const actor = this.actorName();
    return actor === 'Human' ? this.t('humanActor') : actor;
  },

  projectStatusBadgeClass(status) {
    const classes = {
      active: 'bg-teal-50 text-teal-600',
      stopped: 'bg-amber-50 text-amber-700',
      completed: 'bg-slate-100 text-slate-500',
    };
    return classes[status] || 'bg-slate-100 text-slate-500';
  },

  statusLabel(status) {
    const key = 'projectStatus' + status.charAt(0).toUpperCase() + status.slice(1);
    return this.t(key);
  },

  // --- integration helpers: provide these from the host app ---

  language: 'en',

  localPrefs: { actor_name: 'Human' },

  /** Simple translation lookup; override with full translations when available. */
  t(key) {
    // fallback: return key as-is when translations are not loaded
    return this.translations?.[this.language]?.[key] || key;
  },

  translations: {
    en: {
      humanActor: 'Human',
      projectStatusActive: 'ACTIVE',
      projectStatusStopped: 'STOPPED',
      projectStatusCompleted: 'COMPLETED',
    },
    zh: {
      humanActor: '本地用户',
      projectStatusActive: '运行中',
      projectStatusStopped: '已停止',
      projectStatusCompleted: '已完成',
    },
  },

};
