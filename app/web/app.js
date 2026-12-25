// MushafReels — frontend logic (Alpine.js)

function app() {
  return {
    view: 'home',
    sidebarOpen: false,
    busy: false,
    surahs: [],
    reciters: [],
    projects: [],
    project: { id: null, name: 'مشروع جديد', surah: 1, ayah_start: 1, ayah_end: 7, reciter: 'alafasy' },
    tab: 'quran',
    tabs: [
      { id: 'quran',   label: 'القرآن' },
      { id: 'images',  label: 'الخلفية' },
      { id: 'font',    label: 'الخط' },
      { id: 'effects', label: 'الجودة' },
      { id: 'export',  label: 'التصدير' },
    ],
    ayahs: [],
    images: [],
    settings: {
      template: 'cream',
      font_name: 'Amiri',
      font_size: 180,
      font_color: '#2f613d',
      margin_v: 420,
      outline: 3.0,
      shadow: 2.0,
      fade_ms: 350,
      crf: 22,
      fps: 30,
      preset: 'veryfast',
      aspect: '9_16',
      alignment: 2,
      translation: '',
      watermark_text: '',
      watermark_position: 'top_right',
      watermark_size: 56,
      watermark_opacity: 0.75,
      show_surah_title: false,
      ambient_sound: 'none',
      ambient_volume: 0.12,
    },
    templates: [
      { id: 'cream', label: 'كريمي فاتح', font_name: 'Amiri', font_color: '#2f613d', alignment: 2, margin_v: 420 },
      { id: 'night', label: 'ليلي أخضر', font_name: 'Amiri', font_color: '#ffffff', alignment: 5, margin_v: 280 },
      { id: 'classic', label: 'كلاسيكي ورقي', font_name: 'Scheherazade New', font_color: '#5c3a2a', alignment: 2, margin_v: 420 },
      { id: 'nature', label: 'طبيعة', font_name: 'Amiri', font_color: '#ffffff', alignment: 5, margin_v: 280 },
      { id: 'cinematic', label: 'سينمائي داكن', font_name: 'Amiri Quran', font_color: '#ffffff', alignment: 5, margin_v: 280 },
      { id: 'minimal', label: 'أبيض بسيط', font_name: 'Amiri', font_color: '#1f242a', alignment: 5, margin_v: 280 },
    ],
    translations: [
      { id: '', label: 'بدون ترجمة' },
      { id: 'en.sahih', label: 'الإنجليزية (Sahih International)' },
      { id: 'fr.hamidullah', label: 'الفرنسية (Hamidullah)' },
      { id: 'ur.jalandhry', label: 'الأوردو (Jalandhari)' },
      { id: 'es.garcia', label: 'الإسبانية (Garcia)' },
      { id: 'de.bubenheim', label: 'الألمانية (Bubenheim)' },
    ],
    ambientSounds: [
      { id: 'none', label: 'بدون' },
      { id: 'rain', label: 'مطر خفيف' },
      { id: 'birds', label: 'عصافير' },
      { id: 'wind', label: 'هواء هادئ' },
      { id: 'ocean', label: 'أمواج بحر' },
    ],
    aspectOptions: [
      { id: '9_16', label: '9:16 ريلز/تيك توك (1080×1920)' },
      { id: '16_9', label: '16:9 يوتيوب (1920×1080)' },
      { id: '1_1',  label: '1:1 انستا مربع (1080×1080)' },
      { id: '4_5',  label: '4:5 انستا بورتريه' },
    ],
    renderJob: { id: null, pct: 0, message: '', output_url: null },
    toast: { show: false, msg: '', type: 'info' },

    emptyProject() {
      return { id: null, name: 'مشروع جديد', surah: 1, ayah_start: 1, ayah_end: 7, reciter: 'alafasy' };
    },

    async init() {
      lucide.createIcons();
      await Promise.all([this.loadSurahs(), this.loadReciters(), this.loadProjects()]);
      this.$watch('view', () => this.$nextTick(() => lucide.createIcons()));
      this.$watch('tab', () => this.$nextTick(() => lucide.createIcons()));
      this.$watch('images', () => this.$nextTick(() => lucide.createIcons()));
    },

    async loadSurahs() {
      const r = await fetch('/api/quran/surahs');
      this.surahs = await r.json();
    },
    async loadReciters() {
      const r = await fetch('/api/quran/reciters');
      this.reciters = await r.json();
    },
    async loadProjects() {
      const r = await fetch('/api/projects');
      this.projects = await r.json();
    },

    currentSurah() {
      return this.surahs.find(s => s.id === this.project.surah) || { ayah_count: 7 };
    },
    surahName(id) {
      const s = this.surahs.find(s => s.id === id);
      return s ? s.name_ar : '';
    },

    onSurahChange() {
      const s = this.currentSurah();
      if (this.project.ayah_end > s.ayah_count) this.project.ayah_end = s.ayah_count;
      if (this.project.ayah_start > s.ayah_count) this.project.ayah_start = 1;
      this.ayahs = [];
    },
    useWholeSurah() {
      this.project.ayah_start = 1;
      this.project.ayah_end = this.currentSurah().ayah_count;
    },

    statusLabel(s) {
      return { draft: 'مسودة', rendering: 'جاري التركيب', done: 'منتهي', error: 'خطأ' }[s] || s;
    },
    formatDate(s) {
      if (!s) return '';
      try { return new Date(s).toLocaleDateString('ar-EG', { year: 'numeric', month: 'short', day: 'numeric' }); }
      catch { return s; }
    },
    formatDuration(secs) {
      if (!secs) return '0 ث';
      const m = Math.floor(secs / 60);
      const s = Math.round(secs - m*60);
      if (m === 0) return this.toArabicNum(s) + ' ث';
      return `${this.toArabicNum(m)}:${String(s).padStart(2,'0')}`;
    },
    toArabicNum(n) {
      if (n === undefined || n === null) return '';
      return String(n).replace(/[0-9]/g, d => '٠١٢٣٤٥٦٧٨٩'[d]);
    },
    applyTemplate() {
      const t = this.templates.find(x => x.id === this.settings.template);
      if (!t) return;
      this.settings.font_name = t.font_name;
      this.settings.font_color = t.font_color;
      this.settings.alignment = t.alignment;
      this.settings.margin_v = t.margin_v;
    },
    hexToAss(hex) {
      const m = /^#?([0-9a-f]{6})$/i.exec(hex || '');
      if (!m) return null;
      const n = m[1];
      return `&H00${n.slice(4,6)}${n.slice(2,4)}${n.slice(0,2)}`.toUpperCase();
    },
    totalDuration() {
      return this.ayahs.reduce((acc, a) => acc + (a.duration || 0), 0);
    },

    showToast(msg, type = 'info') {
      this.toast = { show: true, msg, type };
      setTimeout(() => { this.toast.show = false; }, 3000);
    },

    async newProject() {
      this.project = this.emptyProject();
      this.ayahs = [];
      this.images = [];
      this.tab = 'quran';
      this.view = 'project';
      this.$nextTick(() => lucide.createIcons());
    },

    async quickFatiha() {
      this.project = { id: null, name: 'الفاتحة — تجربة سريعة', surah: 1, ayah_start: 1, ayah_end: 7, reciter: 'alafasy' };
      this.ayahs = [];
      this.images = [];
      this.tab = 'quran';
      this.view = 'project';
      this.$nextTick(() => lucide.createIcons());
      await this.prepareAyahs();
    },

    openProject(p) {
      this.project = { ...this.emptyProject(), ...p };
      if (p.settings) {
        const { images, ...rest } = p.settings;
        this.settings = { ...this.settings, ...rest };
        this.images = Array.isArray(images) ? images : [];
      } else {
        this.images = [];
      }
      this.ayahs = [];
      this.tab = 'quran';
      this.view = 'project';
      this.$nextTick(() => lucide.createIcons());
    },

    async saveProject() {
      const payload = {
        name: this.project.name,
        surah: this.project.surah,
        ayah_start: this.project.ayah_start,
        ayah_end: this.project.ayah_end,
        reciter: this.project.reciter,
        settings: { ...this.settings, images: this.images },
      };
      let r;
      if (this.project.id) {
        r = await fetch(`/api/projects/${this.project.id}`, {
          method: 'PUT', headers: {'Content-Type':'application/json'},
          body: JSON.stringify(payload),
        });
      } else {
        r = await fetch('/api/projects', {
          method: 'POST', headers: {'Content-Type':'application/json'},
          body: JSON.stringify(payload),
        });
      }
      const data = await r.json();
      this.project.id = data.id;
      this.showToast('تم الحفظ');
      await this.loadProjects();
    },

    reciterFolder() {
      const r = this.reciters.find(r => r.id === this.project.reciter);
      return r ? r.folder : 'Alafasy_128kbps';
    },

    async prepareAyahs() {
      this.busy = true;
      try {
        const url = `/api/quran/prepare?surah=${this.project.surah}&start=${this.project.ayah_start}&end=${this.project.ayah_end}&reciter=${encodeURIComponent(this.reciterFolder())}&translation=${encodeURIComponent(this.settings.translation)}`;
        const r = await fetch(url);
        if (!r.ok) throw new Error('prepare failed');
        const data = await r.json();
        this.ayahs = data.ayahs;
        this.showToast(`تم تحضير ${this.toArabicNum(this.ayahs.length)} آية`);
      } catch (e) {
        this.showToast('فشل التحضير: ' + e.message, 'error');
        console.error(e);
      } finally {
        this.busy = false;
      }
    },

    async uploadImages(ev) {
      const files = Array.from(ev.target.files || []);
      for (const f of files) {
        const fd = new FormData();
        fd.append('file', f);
        const r = await fetch('/api/media/upload', { method: 'POST', body: fd });
        if (!r.ok) { this.showToast('فشل رفع صورة', 'error'); continue; }
        const data = await r.json();
        this.images.push({
          id: data.id,
          path: data.path,
          preview: `/api/media/files/${data.id}`,
          ayah_start: this.project.ayah_start,
          ayah_end: this.project.ayah_end,
          effect: 'ken_burns_in',
        });
      }
      ev.target.value = '';
      this.$nextTick(() => lucide.createIcons());
    },

    async startRender() {
      if (this.ayahs.length === 0) { this.showToast('حضّر الآيات أولاً', 'error'); return; }
      this.busy = true;
      this.renderJob = { id: null, pct: 0, message: 'الإعداد...', output_url: null };
      try {
        const body = {
          project_id: this.project.id || 0,
          surah: this.project.surah,
          ayah_start: this.project.ayah_start,
          ayah_end: this.project.ayah_end,
          reciter_folder: this.reciterFolder(),
          aspect: this.settings.aspect,
          image_ranges: this.images.map(im => ({
            path: im.path,
            ayah_start: im.ayah_start,
            ayah_end: im.ayah_end,
            effect: im.effect,
          })),
          template: this.settings.template,
          font_name: this.settings.font_name,
          font_size: this.settings.font_size,
          font_color: this.hexToAss(this.settings.font_color),
          translation: this.settings.translation,
          watermark_text: this.settings.watermark_text,
          watermark_position: this.settings.watermark_position,
          watermark_size: this.settings.watermark_size,
          watermark_opacity: this.settings.watermark_opacity,
          show_surah_title: this.settings.show_surah_title,
          ambient_sound: this.settings.ambient_sound,
          ambient_volume: this.settings.ambient_volume,
          outline: this.settings.outline,
          shadow: this.settings.shadow,
          margin_v: this.settings.margin_v,
          alignment: this.settings.alignment,
          fps: this.settings.fps,
          crf: this.settings.crf,
          preset: this.settings.preset,
          fade_ms: this.settings.fade_ms,
        };
        const r = await fetch('/api/render', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify(body),
        });
        const data = await r.json();
        this.renderJob.id = data.job_id;
        this.subscribeJob(data.job_id);
      } catch (e) {
        this.showToast('فشل بدء التركيب', 'error');
        this.busy = false;
      }
    },

    subscribeJob(jobId) {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws';
      const ws = new WebSocket(`${proto}://${location.host}/api/render/ws/${jobId}`);
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === 'progress') {
            this.renderJob.pct = msg.pct;
            this.renderJob.message = msg.message;
          } else if (msg.type === 'done') {
            this.renderJob.pct = 1.0;
            this.renderJob.message = msg.message || 'اكتمل';
            this.renderJob.output_url = msg.output_url + '?t=' + Date.now();
            this.busy = false;
            this.showToast('الفيديو جاهز');
            ws.close();
          } else if (msg.type === 'error') {
            this.renderJob.message = 'خطأ: ' + msg.message;
            this.busy = false;
            this.showToast('فشل التركيب: ' + msg.message, 'error');
            ws.close();
          }
        } catch (e) { console.error(e); }
      };
      ws.onerror = () => { this.busy = false; this.showToast('انقطع الاتصال', 'error'); };
    },
  };
}

window.app = app;
