// Asimon API helpers
const AsimonApi = {

  async api(method, path, body) {
    const opts = { method, headers: { 'Content-Type': 'application/json' } };
    const token = this.localPrefs.control_token?.trim();
    if (token) opts.headers.Authorization = `Bearer ${token}`;
    if (body) opts.body = JSON.stringify(body);
    const r = await fetch(path, opts);
    if (r.status === 204) return null;
    const data = await r.json();
    if (!r.ok) {
      let msg = `HTTP ${r.status}`;
      if (typeof data.detail === 'string') msg = data.detail;
      else if (Array.isArray(data.detail)) msg = data.detail.map(e => e.msg).join('; ');
      throw new Error(msg);
    }
    return data;
  },

  async fetchText(path) {
    const headers = {};
    const token = this.localPrefs.control_token?.trim();
    if (token) headers.Authorization = `Bearer ${token}`;
    const r = await fetch(path, { headers });
    const text = await r.text();
    if (!r.ok) {
      let detail = text;
      try {
        const data = JSON.parse(text);
        detail = data.detail || text;
      } catch {}
      throw new Error(detail || `HTTP ${r.status}`);
    }
    return text;
  },

  showToast(msg, type = 'info') {
    this.toast = { show: true, message: msg, type };
    setTimeout(() => this.toast.show = false, 3000);
  },

  setLanguage(language) {
    if (!this.translations[language]) return;
    this.language = language;
    localStorage.setItem('asimon-language', language);
  },

  async loadProjects() {
    try { this.projects = await this.api('GET', '/projects'); } catch(e) { console.error(e); }
  },

  async loadProject(id) {
    try {
      this.project = await this.api('GET', `/projects/${id}`);
      await this.loadChallenges(id, { silent: true });
    } catch(e) {
      this.showToast(e.message, 'error');
    }
  },

  async loadSettings() {
    try {
      const s = await this.api('GET', '/settings');
      this.settingsForm.intent_timeout = s.intent_timeout;
      this.settingsForm.reason_timeout = s.reason_timeout;
    } catch(e) { console.error(e); }
  },

  async saveServerSettings() {
    try {
      await this.api('PUT', '/settings', this.settingsForm);
      this.showSettings = false;
      this.showToast('Server settings saved');
    } catch(e) { this.showToast(e.message, 'error'); }
  },

  async createProject() {
    let projectId = null;
    try {
      const actor = AsimonUtils.actorName();
      const hintContents = this.newProject.hints.filter(h => h.content?.trim());
      const profile = this.buildCtfProjectProfile();
      const body = {
        title: this.newProject.title,
        origin: this.newProject.origin.trim() || profile.origin,
        goal: this.newProject.goal.trim() || profile.goal,
      };
      const hints = hintContents.map(h => ({ content: h.content.trim(), creator: actor }));
      if (hints.length > 0) body.hints = hints;
      const data = await this.api('POST', '/projects', body);
      projectId = data.project.id;
      const challenge = await this.api('POST', `/projects/${projectId}/challenges`, {
        target_url: this.newProject.target_url,
        challenge_type: (this.newProject.challenge_type || 'Web CTF').trim(),
        goal: profile.challengeGoal,
        allowed_hosts: AsimonUtils.parseAllowedHosts(this.newProject.allowed_hosts),
        budget: {
          max_rounds: Number(this.newProject.budget.max_rounds) || 8,
          max_tool_calls: Number(this.newProject.budget.max_tool_calls) || 40,
          max_seconds: Number(this.newProject.budget.max_seconds) || 120,
        },
      });
      this.showNewProject = false;
      this.resetNewProjectForm();
      await this.loadProjects();
      await this.openProject(data.project.id, { tab: 'ctf' });
      await this.selectChallenge(challenge.id);
      await this.loadChallengeWriteup(challenge.id);
      this.showToast('Project created');
    } catch(e) {
      if (projectId) {
        try { await this.api('DELETE', `/projects/${projectId}`); } catch (_) {}
      }
      this.showToast(e.message, 'error');
    }
  },

  buildCtfProjectProfile() {
    const target = this.newProject.target_url.trim();
    const challengeType = this.newProject.challenge_type.trim() || 'Web CTF';
    const allowed = AsimonUtils.parseAllowedHosts(this.newProject.allowed_hosts);
    const allowedText = allowed.length ? allowed.join(', ') : AsimonUtils.hostFromUrl(target);
    const origin = [
      `Authorized CTF target is ${target}.`,
      `Target profile: ${challengeType}.`,
      `Allowed hosts: ${allowedText}.`,
    ].join(' ');
    const challengeGoal = `Solve ${challengeType} at ${target}, identify a valid flag if present, and preserve reproducible evidence.`;
    const goal = `Complete the authorized CTF assessment through the project worker, identify a valid flag if present, and record a reproducible evidence path.`;
    return { origin, goal, challengeGoal };
  },

  refreshGeneratedProjectFacts() {
    const profile = this.buildCtfProjectProfile();
    this.newProject.origin = profile.origin;
    this.newProject.goal = profile.goal;
  },

  resetNewProjectForm() {
    this.newProject = {
      title: '',
      target_url: '',
      challenge_type: '',
      allowed_hosts: [{ value: '' }],
      origin: '',
      goal: '',
      budget: { max_rounds: 8, max_tool_calls: 40, max_seconds: 120 },
      hints: [{ content: '' }],
      base_url: 'https://api.deepseek.com/v1',
      api_key: '',
    };
  },

  async toggleProjectStop() {
    if (!this.selectedProjectId || !this.project || this.project.project.status === 'completed') return;
    const nextStatus = this.project.project.status === 'active' ? 'stopped' : 'active';
    try {
      await this.setProjectStatus(this.selectedProjectId, nextStatus);
    } catch (e) {
      this.showToast(e.message, 'error');
    }
  },

  async toggleProjectStopById(projectId, currentStatus) {
    if (!projectId || currentStatus === 'completed') return;
    const nextStatus = currentStatus === 'active' ? 'stopped' : 'active';
    try {
      await this.setProjectStatus(projectId, nextStatus);
    } catch (e) {
      this.showToast(e.message, 'error');
    }
  },

  async setProjectStatus(projectId, status, options = {}) {
    const { reload = true, toast = true } = options;
    const updated = await this.api('PUT', `/projects/${projectId}/status`, { status });
    const projectSummary = this.projects.find(item => item.id === projectId);
    if (projectSummary) {
      projectSummary.status = updated.status;
      projectSummary.reason = updated.reason;
    }
    if (this.selectedProjectId === projectId && this.project) {
      this.project.project.status = updated.status;
      this.project.project.reason = updated.reason;
      if (!this.projectIsActive()) {
        this.showIntentModal = false;
        this.showConcludeModal = false;
        this.showCompleteModal = false;
      }
      if (!this.projectCanWriteHints()) {
        this.showHintModal = false;
      }
    }
    if (reload) await this.loadProjects();
    if (toast) this.showToast(status === 'stopped' ? 'Project stopped' : 'Project resumed');
    return updated;
  },

  async stopAllActiveProjects() {
    const activeProjects = this.projects.filter(project => project.status === 'active');
    if (activeProjects.length === 0 || this.isStoppingAllProjects) return;
    this.isStoppingAllProjects = true;
    try {
      const results = await Promise.allSettled(
        activeProjects.map(project => this.setProjectStatus(project.id, 'stopped', { reload: false, toast: false }))
      );
      await this.loadProjects();
      const successCount = results.filter(result => result.status === 'fulfilled').length;
      const failureCount = results.length - successCount;
      if (failureCount === 0) {
        this.showToast(`Stopped ${successCount} active project${successCount === 1 ? '' : 's'}`);
      } else {
        this.showToast(`Stopped ${successCount} projects, ${failureCount} failed`, 'error');
      }
    } catch (e) {
      this.showToast(e.message, 'error');
    } finally {
      this.isStoppingAllProjects = false;
    }
  },

  async renameProject() {
    const projectId = this.renameForm.projectId || this.selectedProjectId;
    if (!projectId) return;
    try {
      const updated = await this.api('PUT', `/projects/${projectId}/title`, {
        title: this.renameForm.title,
      });
      const projectSummary = this.projects.find(item => item.id === projectId);
      if (projectSummary) {
        projectSummary.title = updated.title;
      }
      if (this.selectedProjectId === projectId && this.project) {
        this.project.project.title = updated.title;
      }
      this.showRenameModal = false;
      this.renameForm = { projectId: '', originalTitle: '', title: '' };
      await this.loadProjects();
      this.showToast('Project renamed');
    } catch (e) {
      this.showToast(e.message, 'error');
    }
  },

  async reopenProject() {
    const projectId = this.reopenForm.projectId || this.selectedProjectId;
    if (!projectId) return;
    try {
      const actor = AsimonUtils.actorName();
      await this.api('POST', `/projects/${projectId}/reopen`, {
        description: this.reopenForm.description,
        creator: actor,
      });
      this.showReopenModal = false;
      this.reopenForm = { projectId: '', projectTitle: '', description: '' };
      await this.loadProjects();
      if (this.selectedProjectId === projectId && this.view === 'graph') {
        await this.loadProject(projectId);
        this.updateGraph();
      }
      this.showToast('Project reopened');
    } catch (e) {
      this.showToast(e.message, 'error');
    }
  },

  deleteProject() {
    if (!this.selectedProjectId) return;
    this.requestDeleteProject(this.selectedProjectId, this.project?.project?.title || '', this.project?.project?.status || '');
  },

  deleteProjectById(projectId, projectTitle = '', projectStatus = '') {
    this.requestDeleteProject(projectId, projectTitle, projectStatus);
  },

  async confirmDeleteProject() {
    const projectId = this.deleteConfirm.id;
    if (!projectId || this.isDeletingProject) return;
    try {
      this.isDeletingProject = true;
      await this.api('DELETE', `/projects/${projectId}`);
      this.closeDeleteModal(true);
      if (this.selectedProjectId === projectId && this.view === 'graph') {
        this.backToList();
      } else {
        await this.loadProjects();
      }
      this.showToast(`Deleted ${projectId}`);
    } catch (e) {
      this.showToast(e.message, 'error');
    } finally {
      this.isDeletingProject = false;
      if (!this.showDeleteModal) this.deleteConfirm = { id: '', title: '', status: '' };
    }
  },

  requestDeleteProject(projectId, projectTitle = '', projectStatus = '') {
    if (!projectId) return;
    this.deleteConfirm = { id: projectId, title: projectTitle, status: projectStatus };
    this.showDeleteModal = true;
  },

  closeDeleteModal(force = false) {
    if (this.isDeletingProject && !force) return;
    this.showDeleteModal = false;
    this.deleteConfirm = { id: '', title: '', status: '' };
  },

  async loadChallenges(projectId = this.selectedProjectId, options = {}) {
    if (!projectId) return;
    try {
      this.challenges = await this.api('GET', `/projects/${projectId}/challenges`);
      const stillSelected = this.challenges.some(item => item.id === this.selectedChallengeId);
      if (!stillSelected && this.challenges.length > 0) {
        this.selectedChallengeId = this.challenges[this.challenges.length - 1].id;
        await this.loadChallengeDetail(this.selectedChallengeId, { silent: true });
        if (this.sideTab === 'ctf' && !this.challengeWriteup) await this.loadChallengeWriteup(this.selectedChallengeId);
      } else if (!stillSelected) {
        this.selectedChallengeId = '';
        this.selectedChallengeDetail = null;
        this.challengeWriteup = '';
      } else if (this.sideTab === 'ctf' || this.sideTab === 'tools') {
        await this.loadChallengeDetail(this.selectedChallengeId, { silent: true });
      }
    } catch (e) {
      if (!options.silent) this.showToast(e.message, 'error');
    }
  },

  async selectChallenge(challengeId) {
    this.selectedChallengeId = challengeId;
    this.challengeWriteup = '';
    await this.loadChallengeDetail(challengeId);
    if (this.sideTab === 'ctf') await this.loadChallengeWriteup(challengeId);
  },

  async loadChallengeDetail(challengeId = this.selectedChallengeId, options = {}) {
    if (!this.selectedProjectId || !challengeId) return;
    try {
      this.selectedChallengeDetail = await this.api('GET', `/projects/${this.selectedProjectId}/challenges/${challengeId}`);
    } catch (e) {
      if (!options.silent) this.showToast(e.message, 'error');
    }
  },

  async loadChallengeWriteup(challengeId = this.selectedChallengeId) {
    if (!this.selectedProjectId || !challengeId) return;
    try {
      this.challengeWriteup = await this.fetchText(`/projects/${this.selectedProjectId}/challenges/${challengeId}/writeup`);
    } catch (e) {
      this.showToast(e.message, 'error');
    }
  },

  async downloadChallengeWriteup(challengeId = this.selectedChallengeId) {
    if (!this.selectedProjectId || !challengeId) return;
    try {
      const text = this.challengeWriteup || await this.fetchText(`/projects/${this.selectedProjectId}/challenges/${challengeId}/writeup`);
      this.challengeWriteup = text;
      const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${this.selectedProjectId}-${challengeId}-writeup.md`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (e) {
      this.showToast(e.message, 'error');
    }
  },

  async runChallenge(challengeId = this.selectedChallengeId) {
    if (!this.selectedProjectId || !challengeId || this.challengeLoading) return;
    this.challengeLoading = true;
    try {
      this.selectedChallengeDetail = await this.api('POST', `/projects/${this.selectedProjectId}/challenges/${challengeId}/run`, {
        strategy: this.ctfRunStrategy,
      });
      await this.loadChallenges(this.selectedProjectId, { silent: true });
      await this.loadChallengeWriteup(challengeId);
      this.showToast(`Ran ${challengeId} with ${this.ctfRunStrategy}`);
    } catch (e) {
      this.showToast(e.message, 'error');
    } finally {
      this.challengeLoading = false;
    }
  },

  async createChallengeRun() {
    if (!this.selectedProjectId || this.challengeLoading) return;
    this.challengeLoading = true;
    try {
      const body = {
        target_url: this.ctfForm.target_url,
        goal: this.ctfForm.goal,
        allowed_hosts: AsimonUtils.parseAllowedHosts(this.ctfForm.allowed_hosts),
        budget: {
          max_rounds: Number(this.ctfForm.max_rounds) || 8,
          max_tool_calls: Number(this.ctfForm.max_tool_calls) || 40,
          max_seconds: Number(this.ctfForm.max_seconds) || 120,
        },
      };
      const created = await this.api('POST', `/projects/${this.selectedProjectId}/challenges`, body);
      await this.loadChallenges(this.selectedProjectId);
      await this.selectChallenge(created.id);
      this.showToast(`Created ${created.id}`);
    } catch (e) {
      this.showToast(e.message, 'error');
    } finally {
      this.challengeLoading = false;
    }
  },

  openReopenProject(projectId, projectTitle = '') {
    if (!projectId) return;
    this.reopenForm = { projectId, projectTitle, description: '' };
    this.showReopenModal = true;
  },

  openRenameProject(projectId, projectTitle = '') {
    if (!projectId) return;
    this.renameForm = { projectId, originalTitle: projectTitle, title: projectTitle };
    this.showRenameModal = true;
    this.$nextTick(() => {
      this.$refs.renameTitleInput?.focus();
      this.$refs.renameTitleInput?.select?.();
    });
  },

  backToList(fromRoute) {
    if (this.replay.active) {
      this.stopReplayTimer();
      this.replay.active = false;
      this.replay.playing = false;
      this.replay.frames = [];
      this.replay.visibleEvents = [];
      this.replay.frameIndex = -1;
      this.replay.sourceProject = null;
      this._timelineEventsCacheProject = null;
      this._timelineEventsCache = [];
      this.polling = true;
    }
    this.view = 'list';
    this.shouldRestoreProjectListScroll = true;
    this.project = null;
    this.selectedProjectId = '';
    this.challenges = [];
    this.selectedChallengeId = '';
    this.selectedChallengeDetail = null;
    this.challengeWriteup = '';
    this.selectedNode = null;
    this.selectedFacts = [];
    this.selectedTimelineEntryId = null;
    this.teardownAutoFit();
    if (this.cy) { this.cy.destroy(); this.cy = null; }
    if (!fromRoute) location.hash = '/';
    this.loadProjects().then(() => this.restoreProjectListScroll());
  },

  async openProject(id, options = {}) {
    if (this.replay.active) {
      this.stopReplayTimer();
      this.replay.active = false;
      this.replay.playing = false;
      this.replay.frames = [];
      this.replay.visibleEvents = [];
      this.replay.frameIndex = -1;
      this.replay.sourceProject = null;
      this._timelineEventsCacheProject = null;
      this._timelineEventsCache = [];
      this.polling = true;
    }
    this.rememberProjectListScroll();
    this.selectedProjectId = id;
    this.selectedNode = null;
    this.selectedFacts = [];
    this.selectedTimelineEntryId = null;
    if (options.tab && ['detail', 'timeline', 'hints', 'ctf', 'tools'].includes(options.tab)) this.sideTab = options.tab;
    await this.loadProject(id);
    this.view = 'graph';
    const desiredHash = options.tab && options.tab !== 'detail' ? `#/projects/${id}/${options.tab}` : `#/projects/${id}`;
    if (!options.preserveHash && location.hash !== desiredHash) location.hash = desiredHash.replace(/^#/, '');
    this.$nextTick(() => {
      const clampedWidth = this.clampPanelWidth(this.sidePanelWidth);
      if (clampedWidth !== this.sidePanelWidth) {
        this.sidePanelWidth = clampedWidth;
        this.saveSidePanelWidth();
      }
      this.teardownAutoFit();
      if (this.cy) { this.cy.destroy(); this.cy = null; }
      this.initGraph();
    });
  },

};
