// Asimon Cytoscape graph module
// Extracted from index.html for maintainability
const AsimonGraph = {

  // ========== Graph Initialization ==========

  initGraph() {
    const container = document.getElementById('cy');
    if (!container) return;
    const { nodes, edges } = this.buildElements();
    const rawCy = cytoscape({
      container,
      elements: [...nodes, ...edges],
      style: this.graphStyles(),
      layout: this.layoutOpts(),
      minZoom: 0.15, maxZoom: 3.5,
    });
    this.cy = rawCy;
    const self = this;
    rawCy.on('tap', 'node', e => self.onNodeTap(e));
    rawCy.on('tap', 'edge', e => self.onEdgeTap(e));
    rawCy.on('tap', e => { if (e.target === rawCy) self.clearSelection(); });
    this.pulseActive();
    this.setupAutoFit();
  },

  buildElements() {
    const nodes = [];
    const edges = [];
    for (const f of this.project.facts) {
      const nodeType = f.id === 'origin' ? 'origin' : f.id === 'goal' ? 'goal' : 'fact';
      const label = this.summarizeFactLabel(f);
      const size = this.factNodeSize(label, nodeType);
      nodes.push({ classes: nodeType === 'fact' ? this.completedCycleClass(f.ooda_cycle) : '', data: {
        id: f.id,
        label,
        description: f.description,
        nodeType,
        width: size.width,
        height: size.height,
      }});
    }
    for (const intent of this.project.intents) {
      const lbl = this.intentGraphLabel(intent);
      if (intent.to) {
        for (const src of intent.from) {
          edges.push({ classes: this.completedCycleClass(intent.ooda_cycle), data: { id: `${intent.id}_${src}`, source: src, target: intent.to, intentId: intent.id, label: lbl, status: 'concluded' }});
        }
      } else {
        const phId = `_ph_${intent.id}`;
        const nodeSize = this.openIntentNodeSize(intent);
        const nodeType = this.openIntentNodeType(intent);
        nodes.push({ data: {
          id: phId,
          label: this.openIntentNodeLabel(intent),
          description: intent.description,
          nodeType,
          intentId: intent.id,
          width: nodeSize.width,
          height: nodeSize.height,
        }});
        for (const src of intent.from) {
          edges.push({ data: { id: `${intent.id}_${src}`, source: src, target: phId, intentId: intent.id, label: lbl, status: nodeType }});
        }
        if (this.isBootstrapIntent(intent)) {
          edges.push({ data: { id: `${intent.id}_goal`, source: phId, target: 'goal', intentId: intent.id, label: '', status: nodeType, edgeType: 'bootstrap_scope' }});
        }
      }
    }
    return { nodes, edges };
  },

  // ========== Graph Styles & Layout ==========

  graphStyles() {
    const common = { 'text-valign':'center','text-halign':'center','font-family':'-apple-system,BlinkMacSystemFont,Inter,sans-serif' };
    return [
      { selector: 'node[nodeType="origin"]', style: { ...common, shape:'round-rectangle','background-color':'#14b8a6',label:'data(label)',color:'#fff','font-size':'11px','font-weight':'bold','text-wrap':'wrap','text-max-width':'92px','text-overflow-wrap':'anywhere',width:'data(width)',height:'data(height)','border-width':0 }},
      { selector: 'node[nodeType="goal"]', style: { ...common, shape:'round-rectangle','background-color':'#f43f5e',label:'data(label)',color:'#fff','font-size':'11px','font-weight':'bold','text-wrap':'wrap','text-max-width':'92px','text-overflow-wrap':'anywhere',width:'data(width)',height:'data(height)','border-width':0 }},
      { selector: 'node[nodeType="fact"]', style: { ...common, shape:'round-rectangle','background-color':'#6366f1',label:'data(label)',color:'#fff','font-size':'10px','font-weight':'bold','text-wrap':'wrap','text-max-width':'116px','text-overflow-wrap':'anywhere',width:'data(width)',height:'data(height)','border-width':0 }},
      { selector: 'node[nodeType="in_progress"]', style: { ...common, shape:'ellipse','background-color':'#f59e0b','background-opacity':0.8,label:'?',color:'#fff','font-size':'11px','font-weight':'bold',width:22,height:22,'border-width':2,'border-color':'#d97706' }},
      { selector: 'node[nodeType="unclaimed"]', style: { ...common, shape:'ellipse','background-color':'#cbd5e1','background-opacity':0.5,label:'?',color:'#94a3b8','font-size':'11px','font-weight':'bold',width:20,height:20,'border-width':1.5,'border-color':'#94a3b8','border-style':'dashed' }},
      { selector: 'node[nodeType="bootstrap_pending"]', style: { ...common, shape:'round-rectangle','background-color':'#fff7ed','background-opacity':0.96,label:'data(label)',color:'#c2410c','font-size':'10px','font-weight':'bold',width:'data(width)',height:'data(height)','border-width':1.5,'border-color':'#fdba74','border-style':'dashed','text-wrap':'wrap','text-max-width':'70px' }},
      { selector: 'node[nodeType="bootstrap_running"]', style: { ...common, shape:'round-rectangle','background-color':'#fb923c','background-opacity':0.96,label:'data(label)',color:'#fff7ed','font-size':'10px','font-weight':'bold',width:'data(width)',height:'data(height)','border-width':2,'border-color':'#ea580c','text-wrap':'wrap','text-max-width':'70px' }},

      { selector: 'edge[status="concluded"]', style: { width:2,'line-color':'#6ee7b7','target-arrow-color':'#6ee7b7','target-arrow-shape':'triangle','curve-style':'bezier',label:'data(label)','font-size':'7px',color:'#94a3b8','text-rotation':'autorotate','text-margin-y':-9,'text-max-width':'80px','text-wrap':'ellipsis','text-background-color':'#f8fafc','text-background-opacity':0.85,'text-background-padding':'2px','text-events':'yes','arrow-scale':0.9 }},
      { selector: 'edge[status="in_progress"]', style: { width:2,'line-color':'#fbbf24','line-style':'dashed','line-dash-pattern':[8,4],'line-dash-offset':0,'target-arrow-color':'#fbbf24','target-arrow-shape':'triangle','curve-style':'bezier',label:'data(label)','font-size':'7px',color:'#b45309','text-rotation':'autorotate','text-margin-y':-9,'text-max-width':'80px','text-wrap':'ellipsis','text-background-color':'#fffbeb','text-background-opacity':0.85,'text-background-padding':'2px','text-events':'yes','arrow-scale':0.9 }},
      { selector: 'edge[status="unclaimed"]', style: { width:1.5,'line-color':'#cbd5e1','line-style':'dashed','line-dash-pattern':[5,5],'target-arrow-color':'#cbd5e1','target-arrow-shape':'triangle','curve-style':'bezier',label:'data(label)','font-size':'7px',color:'#94a3b8','text-rotation':'autorotate','text-margin-y':-9,'text-max-width':'80px','text-wrap':'ellipsis','text-background-color':'#f8fafc','text-background-opacity':0.85,'text-background-padding':'2px','text-events':'yes','arrow-scale':0.7 }},
      { selector: 'edge[status="bootstrap_pending"]', style: { width:2,'line-color':'#fdba74','line-style':'dashed','line-dash-pattern':[8,4],'line-dash-offset':0,'target-arrow-color':'#fdba74','target-arrow-shape':'triangle','curve-style':'bezier',label:'data(label)','font-size':'7px',color:'#c2410c','text-rotation':'autorotate','text-margin-y':-9,'text-max-width':'88px','text-wrap':'ellipsis','text-background-color':'#fff7ed','text-background-opacity':0.92,'text-background-padding':'2px','text-events':'yes','arrow-scale':0.85 }},
      { selector: 'edge[status="bootstrap_running"]', style: { width:2.5,'line-color':'#fb923c','line-style':'dashed','line-dash-pattern':[10,4],'line-dash-offset':0,'target-arrow-color':'#fb923c','target-arrow-shape':'triangle','curve-style':'bezier',label:'data(label)','font-size':'7px',color:'#c2410c','text-rotation':'autorotate','text-margin-y':-9,'text-max-width':'88px','text-wrap':'ellipsis','text-background-color':'#fff7ed','text-background-opacity':0.92,'text-background-padding':'2px','text-events':'yes','arrow-scale':0.95 }},
      { selector: 'edge[edgeType="bootstrap_scope"]', style: { label:'',width:1.8,'curve-style':'bezier','line-style':'dotted','line-dash-pattern':[2,5],'target-arrow-shape':'triangle-backcurve','arrow-scale':0.75,'target-distance-from-node':2 }},
      { selector: '.cycle-1', style: { 'background-color':'#4f46e5','line-color':'#4f46e5','target-arrow-color':'#4f46e5' }},
      { selector: '.cycle-2', style: { 'background-color':'#0f766e','line-color':'#0f766e','target-arrow-color':'#0f766e' }},
      { selector: '.cycle-3', style: { 'background-color':'#b45309','line-color':'#b45309','target-arrow-color':'#b45309' }},
      { selector: '.cycle-4', style: { 'background-color':'#7c3aed','line-color':'#7c3aed','target-arrow-color':'#7c3aed' }},
      { selector: '.cycle-5', style: { 'background-color':'#be123c','line-color':'#be123c','target-arrow-color':'#be123c' }},
      { selector: '.cycle-6', style: { 'background-color':'#0369a1','line-color':'#0369a1','target-arrow-color':'#0369a1' }},

      { selector: '.highlight', style: { 'z-index':999 }},
      { selector: 'edge.highlight', style: { 'z-index':999 }},
      { selector: 'node.focus', style: { 'border-width':3,'border-color':'#312e81','border-opacity':0.95,'z-index':1000 }},
      { selector: 'edge.focus', style: { 'z-index':1000,'overlay-color':'#93c5fd','overlay-opacity':0.22,'overlay-padding':5 }},
      { selector: 'node.selected-fact', style: { 'border-width':0,'underlay-color':'#93c5fd','underlay-padding':8,'underlay-opacity':0.28,'z-index':1001 }},
      { selector: '.faded', style: { opacity:0.5 }},
      { selector: '.fresh', style: { opacity:0 }},
    ];
  },

  layoutEngine(mode = this.layoutMode) {
    if (mode.startsWith('elk')) return 'elk';
    return mode.startsWith('klay') ? 'klay' : 'dagre';
  },

  layoutDirection(mode = this.layoutMode) {
    return mode.endsWith('_lr') ? 'LR' : 'TB';
  },

  layoutOpts(animate = true) {
    const direction = this.layoutDirection();
    if (this.layoutEngine() === 'elk') {
      const elkDirection = direction === 'TB' ? 'DOWN' : 'RIGHT';
      return {
        name: 'elk',
        fit: true,
        padding: 50,
        animate,
        animationDuration: 350,
        animationEasing: 'ease-in-out-cubic',
        elk: {
          algorithm: 'layered',
          'elk.direction': elkDirection,
          'elk.aspectRatio': '1.5',
          'elk.layered.nodePlacement.strategy': 'BRANDES_KOEPF',
          'elk.spacing.nodeNode': '50',
          'elk.layered.spacing.nodeNodeBetweenLayers': '80',
          'elk.spacing.edgeNode': '25',
          'elk.layered.crossingMinimization.strategy': 'LAYER_SWEEP',
          'elk.layered.nodePlacement.bk.fixedAlignment': 'BALANCED',
        },
      };
    }
    if (this.layoutEngine() === 'klay') {
      const isHorizontal = direction === 'LR';
      return {
        name: 'klay',
        fit: true,
        padding: 50,
        animate,
        animationDuration: 400,
        animationEasing: 'ease-in-out-cubic',
        klay: {
          direction: direction === 'TB' ? 'DOWN' : 'RIGHT',
          edgeRouting: 'POLYLINE',
          crossingMinimization: 'LAYER_SWEEP',
          nodeLayering: 'NETWORK_SIMPLEX',
          nodePlacement: 'BRANDES_KOEPF',
          separateConnectedComponents: true,
          spacing: isHorizontal ? 52 : 40,
          inLayerSpacingFactor: isHorizontal ? 1.15 : 1.0,
          thoroughness: 8,
        },
      };
    }
    return {
      name: 'dagre',
      rankDir: direction,
      nodeSep: 60,
      rankSep: 80,
      padding: 50,
      fit: true,
      animate,
      animationDuration: 400,
      animationEasing: 'ease-in-out-cubic',
    };
  },

  updateGraph() {
    if (!this.cy || !this.project) return;
    const { nodes, edges } = this.buildElements();
    const wantNodes = new Set(nodes.map(n => n.data.id));
    const wantEdges = new Set(edges.map(e => e.data.id));
    const previousPositions = this.snapshotNodePositions();
    let changed = false;

    this.cy.nodes().forEach(n => { if (!wantNodes.has(n.id())) { n.remove(); changed = true; } });
    this.cy.edges().forEach(e => { if (!wantEdges.has(e.id())) { e.remove(); changed = true; } });

    for (const n of nodes) {
      const ex = this.cy.getElementById(n.data.id);
      if (ex.length === 0) {
        const initialPosition = this.initialPositionForNode(n.data, previousPositions);
        const a = this.cy.add(initialPosition ? { ...n, position: initialPosition } : n);
        this.fadeInFreshElement(a);
        changed = true;
      } else if (
        ex.data('nodeType') !== n.data.nodeType ||
        ex.data('label') !== n.data.label ||
        ex.data('description') !== n.data.description ||
        ex.data('width') !== n.data.width ||
        ex.data('height') !== n.data.height
      ) {
        ex.data(n.data); changed = true;
      }
    }
    for (const e of edges) {
      const ex = this.cy.getElementById(e.data.id);
      if (ex.length === 0) {
        const a = this.cy.add(e);
        this.fadeInFreshElement(a);
        changed = true;
      } else if (ex.data('status') !== e.data.status || ex.data('label') !== e.data.label) {
        ex.data(e.data);
      }
    }
    if (changed) this.cy.layout(this.layoutOpts()).run();
    this.pulseActive();
    this.refreshGraphDecorations();
  },

  pulseActive() {
    if (!this.cy) return;
    this.cy.nodes('[nodeType="in_progress"], [nodeType="bootstrap_running"]').forEach(node => {
      if (node.scratch('_pulseActive')) return;
      node.scratch('_pulseActive', true);
      const isBootstrap = node.data('nodeType') === 'bootstrap_running';
      const minOpacity = isBootstrap ? 0.55 : 0.35;
      const maxOpacity = isBootstrap ? 0.98 : 0.8;
      const pulseOut = () => {
        if (!node.inside()) {
          node.removeScratch('_pulseActive');
          return;
        }
        node.animate({ style:{'background-opacity':minOpacity} }, { duration:900, complete: pulseIn });
      };
      const pulseIn = () => {
        if (!node.inside()) {
          node.removeScratch('_pulseActive');
          return;
        }
        node.animate({ style:{'background-opacity':maxOpacity} }, { duration:900, complete: pulseOut });
      };
      pulseOut();
    });
    this.cy.edges('[status="in_progress"], [status="bootstrap_running"]').forEach(edge => {
      if (edge.scratch('_flowActive')) return;
      edge.scratch('_flowActive', true);
      const isBootstrap = edge.data('status') === 'bootstrap_running';
      const dashOffset = isBootstrap ? -16 : -12;
      const flow = () => {
        if (!edge.inside() || !['in_progress', 'bootstrap_running'].includes(edge.data('status'))) {
          edge.removeScratch('_flowActive');
          return;
        }
        edge.animate({ style:{'line-dash-offset':dashOffset} }, {
          duration:isBootstrap ? 620 : 700,
          complete:() => {
            if (!edge.inside() || !['in_progress', 'bootstrap_running'].includes(edge.data('status'))) {
              edge.removeScratch('_flowActive');
              return;
            }
            edge.style('line-dash-offset', 0);
            flow();
          }
        });
      };
      flow();
    });
  },

  fitGraph() {
    if (this.cy) this.cy.fit(undefined, 20);
  },

  applySelectedLayout() {
    this.layoutMode = this.isValidLayoutMode(this.layoutMode) ? this.layoutMode : 'dagre_tb';
    this.localPrefs.layout_mode = this.layoutMode;
    this.saveLocalPrefs();
    if (this.cy) this.cy.layout(this.layoutOpts()).run();
  },

  // ========== Node & Edge Interaction ==========

  onNodeTap(e) {
    const node = e.target;
    const id = node.data('id');
    const nt = node.data('nodeType');
    const keepLogFocus = this.sideTab === 'log';

    if (['in_progress', 'unclaimed', 'bootstrap_pending', 'bootstrap_running'].includes(nt)) {
      this.selectIntent(node.data('intentId'));
      if (keepLogFocus) this.scrollTimelineToSelection();
      else this.sideTab = 'detail';
      return;
    }
    if (e.originalEvent.shiftKey) {
      this.toggleFactSelection(id);
      if (keepLogFocus) this.scrollTimelineToSelection();
      else this.sideTab = 'detail';
      return;
    } else {
      this.selectedFacts = [id];
      this.selectFact(id);
    }
    if (keepLogFocus) this.scrollTimelineToSelection();
    else this.sideTab = 'detail';
  },

  onEdgeTap(e) {
    this.selectIntent(e.target.data('intentId'));
    if (this.sideTab === 'log') this.scrollTimelineToSelection();
    else if (this.sideTab === 'tools') return;
    else this.sideTab = 'detail';
  },

  selectIntent(intent) {
    const intentId = typeof intent === 'string' ? intent : intent?.id;
    if (!intentId) return;
    this.selectedFacts = [];
    this.selectedTimelineEntryId = null;
    this.selectedToolCall = null;
    this.selectedNode = { type:'intent', id: intentId };
    this.applyLineageHighlightForIntent(intentId);
  },

  selectFact(fact) {
    const factId = typeof fact === 'string' ? fact : fact?.id;
    if (!factId) return;
    this.selectedToolCall = null;
    if (!this.selectedFacts.includes(factId)) this.selectedFacts = [factId];
    this.selectedTimelineEntryId = null;
    this.selectedNode = { type:'fact', id: factId };
    if (this.selectedFacts.length > 1) {
      this.applyMultiFactSelectionHighlight();
      return;
    }
    this.applyLineageHighlightForFact(factId);
  },

  // ========== Selection Management ==========

  clearSelection() {
    this.clearGraphSelection(false);
  },

  clearGraphSelection(preserveTimeline = false) {
    this.selectedNode = null;
    this.selectedFacts = [];
    if (!preserveTimeline) this.selectedTimelineEntryId = null;
    if (this.cy) this.cy.elements().removeClass('highlight focus faded selected-fact');
  },

  toggleFactSelection(fid) {
    this.selectedTimelineEntryId = null;
    const idx = this.selectedFacts.indexOf(fid);
    if (idx >= 0) {
      this.selectedFacts.splice(idx, 1);
      if (this.selectedFacts.length === 0) {
        this.clearSelection();
        return;
      }
      if (this.selectedNode?.type === 'fact' && this.selectedNode.id === fid) {
        this.selectedNode = { type:'fact', id: this.selectedFacts[this.selectedFacts.length - 1] };
      }
    } else {
      this.selectedFacts.push(fid);
      this.selectedNode = { type:'fact', id: fid };
    }
    this.refreshGraphDecorations();
  },

  removeFactSelection(fid) {
    this.selectedTimelineEntryId = null;
    const idx = this.selectedFacts.indexOf(fid);
    if (idx < 0) return;
    this.selectedFacts.splice(idx, 1);
    if (this.selectedFacts.length === 0) {
      this.clearSelection();
      return;
    }
    if (this.selectedNode?.type === 'fact' && this.selectedNode.id === fid) {
      this.selectedNode = { type:'fact', id: this.selectedFacts[this.selectedFacts.length - 1] };
    }
    this.refreshGraphDecorations();
  },

  // ========== Lineage & Highlighting ==========

  collectFactLineage(fid) {
    const upstreamFacts = new Set();
    const upstreamIntents = new Set();

    const walkFactUpstream = (factId) => {
      if (upstreamFacts.has(factId) || !this.project) return;
      upstreamFacts.add(factId);
      for (const intent of this.project.intents) {
        if (intent.to === factId) walkIntentUpstream(intent.id);
      }
    };

    const walkIntentUpstream = (iid) => {
      if (upstreamIntents.has(iid) || !this.project) return;
      upstreamIntents.add(iid);
      const intent = this.project.intents.find(i => i.id === iid);
      if (!intent) return;
      for (const sourceId of intent.from) walkFactUpstream(sourceId);
    };

    walkFactUpstream(fid);
    return { upstreamFacts, upstreamIntents };
  },

  collectIntentElements(intent, nodeIds, edgeIds) {
    if (intent.to) nodeIds.add(intent.to);
    else nodeIds.add(`_ph_${intent.id}`);
    for (const sourceId of intent.from) {
      nodeIds.add(sourceId);
      edgeIds.add(`${intent.id}_${sourceId}`);
    }
    if (this.isBootstrapIntent(intent)) {
      nodeIds.add('goal');
      edgeIds.add(`${intent.id}_goal`);
    }
  },

  applyLineageHighlightForIntent(intentId) {
    if (!this.cy || !this.project) return;
    const intent = this.project.intents.find(i => i.id === intentId);
    if (!intent) return;
    this.cy.elements().removeClass('highlight focus faded');

    const nodeIds = new Set();
    const edgeIds = new Set();
    this.collectIntentElements(intent, nodeIds, edgeIds);
    const highlightNodes = this.cy.nodes().filter(n => nodeIds.has(n.id()));
    const focusEdges = this.cy.edges().filter(e => edgeIds.has(e.id()));

    highlightNodes.addClass('highlight');
    focusEdges.addClass('focus');

    const visible = highlightNodes.add(focusEdges);
    this.cy.elements().not(visible).addClass('faded');
    this.syncFactSelections();
  },

  applyLineageHighlightForFact(factId) {
    if (!this.cy || !this.project) return;
    const { upstreamFacts, upstreamIntents } = this.collectFactLineage(factId);
    const nodeIds = new Set(upstreamFacts);
    const edgeIds = new Set();

    for (const iid of upstreamIntents) {
      const intent = this.project.intents.find(i => i.id === iid);
      if (intent) this.collectIntentElements(intent, nodeIds, edgeIds);
    }

    this.cy.elements().removeClass('highlight focus faded');
    const highlightNodes = this.cy.nodes().filter(n => nodeIds.has(n.id()));
    const highlightEdges = this.cy.edges().filter(e => edgeIds.has(e.id()));
    const focusNode = this.cy.getElementById(factId);

    highlightNodes.addClass('highlight');
    highlightEdges.addClass('highlight');
    focusNode.addClass('focus');

    const visible = highlightNodes.add(highlightEdges).add(focusNode);
    this.cy.elements().not(visible).addClass('faded');
    this.syncFactSelections();
  },

  applyMultiFactSelectionHighlight() {
    if (!this.cy) return;
    this.cy.elements().removeClass('highlight focus faded selected-fact');
    this.syncFactSelections();
  },

  refreshGraphDecorations() {
    if (!this.selectedNode) {
      this.syncFactSelections();
      return;
    }
    if (this.selectedNode.type === 'intent') this.applyLineageHighlightForIntent(this.selectedNode.id);
    if (this.selectedNode.type === 'fact') {
      if (this.selectedFacts.length > 1 && this.selectedFacts.includes(this.selectedNode.id)) {
        this.applyMultiFactSelectionHighlight();
        return;
      }
      this.applyLineageHighlightForFact(this.selectedNode.id);
    }
  },

  syncFactSelections() {
    if (!this.cy) return;
    this.cy.nodes().removeClass('selected-fact');
    for (const fid of this.selectedFacts) {
      const node = this.cy.getElementById(fid);
      if (node.length > 0) node.addClass('selected-fact');
    }
  },

  // ========== Fact & Intent Queries ==========

  getProducingIntent(fid) {
    return this.project ? this.project.intents.find(i => i.to === fid) || null : null;
  },

  selectedFactId() {
    return this.selectedNode?.type === 'fact' ? this.selectedNode.id : null;
  },

  selectedFactRecord() {
    const factId = this.selectedFactId();
    if (!this.project || !factId) return null;
    return this.project.facts.find(f => f.id === factId) || null;
  },

  selectedFactRecords() {
    if (!this.project || this.selectedFacts.length === 0) return [];
    const factsById = new Map(this.project.facts.map(f => [f.id, f]));
    return this.selectedFacts.map(fid => factsById.get(fid)).filter(Boolean);
  },

  selectedFactProducingIntent() {
    const factId = this.selectedFactId();
    return factId ? this.getProducingIntent(factId) : null;
  },

  selectedIntentId() {
    return this.selectedNode?.type === 'intent' ? this.selectedNode.id : null;
  },

  selectedIntentRecord() {
    const intentId = this.selectedIntentId();
    if (!this.project || !intentId) return null;
    return this.project.intents.find(i => i.id === intentId) || null;
  },

  selectedOpenIntentRecord() {
    const intent = this.selectedIntentRecord();
    if (!intent || intent.to || !this.projectIsActive()) return null;
    return intent;
  },

  selectedActionableOpenIntentRecord() {
    const intent = this.selectedOpenIntentRecord();
    if (!intent) return null;
    const actor = this.actorName();
    return !intent.worker || intent.worker === actor ? intent : null;
  },

  selectedReleasableOpenIntentRecord() {
    const intent = this.selectedOpenIntentRecord();
    if (!intent?.worker) return null;
    return intent.worker === this.actorName() ? intent : null;
  },

  selectedIntentPrimaryActionLabel() {
    const intent = this.selectedOpenIntentRecord();
    if (!intent) return this.t('claim');
    if (!intent.worker) return this.t('claim');
    return intent.worker === this.actorName() ? this.t('heartbeat') : this.t('claimed');
  },

  getFactRecord(fid) {
    return this.project ? this.project.facts.find(f => f.id === fid) || null : null;
  },

  // ========== Labels & Descriptions ==========

  summarizeFactLabel(fact) {
    if (fact.id === 'origin') return this.t('originLabel');
    if (fact.id === 'goal') return this.t('goalLabel');
    const normalized = fact.description.replace(/\s+/g, ' ').trim();
    const factText = this.looksLikeWriteup(normalized) ? this.t('writeupReady') : normalized;
    const chars = Array.from(factText);
    const summary = chars.length <= 24 ? (factText || fact.id) : `${chars.slice(0, 24).join('')}…`;
    const ooda = this.oodaLabel(fact);
    return ooda ? `${ooda}\n${summary}` : summary;
  },

  compactFactDescription(fact) {
    const text = String(fact?.description || '').replace(/\s+/g, ' ').trim();
    if (!text) return fact?.id || '';
    if (this.looksLikeWriteup(text)) return this.t('writeupReady');
    const chars = Array.from(text);
    return chars.length <= 84 ? text : `${chars.slice(0, 84).join('')}…`;
  },

  compactIntentDescription(intent) {
    if (this.isBootstrapIntent(intent)) return 'bootstrap';
    const text = String(intent?.description || '').replace(/\s+/g, ' ').trim();
    if (!text) return intent?.id || '';
    if (this.looksLikeWriteup(text)) return this.t('writeupReady');
    const chars = Array.from(text);
    return chars.length <= 32 ? text : `${chars.slice(0, 32).join('')}…`;
  },

  intentGraphLabel(intent) {
    const phase = this.oodaLabel(intent);
    let action = this.compactIntentDescription(intent);
    if (intent.to === 'goal') action = this.t('completeProject');
    return [phase, action].filter(Boolean).join(' · ');
  },

  oodaLabel(item) {
    const phase = item?.ooda_phase;
    const cycle = item?.ooda_cycle;
    if (!phase && !cycle) return '';
    const phaseLabel = phase ? this.t(phase) : 'OODA';
    return cycle ? `${phaseLabel} · R${cycle}` : phaseLabel;
  },

  isBootstrapIntent(intent) {
    return Boolean(
      intent
      && intent.description === 'bootstrap'
      && intent.creator === 'dispatcher.bootstrap'
      && Array.isArray(intent.from)
      && intent.from.length === 1
      && intent.from[0] === 'origin'
      && intent.to === null,
    );
  },

  looksLikeWriteup(text) {
    return /(^|\n)##\s+/.test(text) || /题目信息|漏洞成因|关键利用步骤|复现步骤|修复建议|Writeup/i.test(text);
  },

  // ========== Node Sizing ==========

  factNodeSize(label, nodeType) {
    const preset = nodeType === 'fact'
      ? { fontSize: 10, maxTextWidth: 116, minWidth: 52, minHeight: 34, paddingX: 10, paddingY: 10 }
      : { fontSize: 11, maxTextWidth: 92, minWidth: 58, minHeight: 38, paddingX: 10, paddingY: 10 };

    const measured = this.measureWrappedText(label, preset.maxTextWidth, preset.fontSize);
    return {
      width: Math.max(preset.minWidth, Math.ceil(measured.width + preset.paddingX * 2)),
      height: Math.max(preset.minHeight, Math.ceil(measured.height + preset.paddingY * 2)),
    };
  },

  measureWrappedText(text, maxWidth, fontSize) {
    const content = (text || '').trim() || ' ';
    const lines = [];
    let currentWidth = 0;
    let currentChars = 0;
    let maxLineWidth = 0;

    const pushLine = () => {
      if (currentChars === 0 && lines.length > 0) lines.push(0);
      else if (currentChars > 0) lines.push(currentWidth);
      maxLineWidth = Math.max(maxLineWidth, currentWidth);
      currentWidth = 0;
      currentChars = 0;
    };

    for (const char of Array.from(content)) {
      if (char === '\n') {
        pushLine();
        continue;
      }
      const charWidth = this.estimateLabelCharWidth(char, fontSize);
      if (currentChars > 0 && currentWidth + charWidth > maxWidth) pushLine();
      currentWidth += charWidth;
      currentChars += 1;
    }

    pushLine();

    const lineCount = Math.max(1, lines.length);
    const lineHeight = fontSize * 1.35;
    return {
      width: Math.min(maxWidth, Math.max(fontSize * 1.6, maxLineWidth)),
      height: lineCount * lineHeight,
    };
  },

  estimateLabelCharWidth(char, fontSize) {
    if (/\s/.test(char)) return fontSize * 0.35;
    if (/[\u1100-\u115F\u2E80-\uA4CF\uAC00-\uD7A3\uF900-\uFAFF\uFE10-\uFE6F\uFF00-\uFF60\uFFE0-\uFFE6]/.test(char)) {
      return fontSize * 1.0;
    }
    return fontSize * 0.58;
  },

  openIntentNodeType(intent) {
    if (this.isBootstrapIntent(intent)) return intent.worker ? 'bootstrap_running' : 'bootstrap_pending';
    return intent.worker ? 'in_progress' : 'unclaimed';
  },

  openIntentNodeLabel(intent) {
    if (this.isBootstrapIntent(intent)) return `Bootstrap\n${this.oodaLabel(intent)}`;
    return this.oodaLabel(intent) || '?';
  },

  openIntentNodeSize(intent) {
    if (this.isBootstrapIntent(intent)) return { width: 92, height: 40 };
    return this.oodaLabel(intent) ? { width: 76, height: 30 } : { width: 22, height: 22 };
  },

  // ========== Graph Navigation ==========

  centerGraphOnElements(eles) {
    if (!this.cy || !eles || eles.length === 0) return;
    if (this._centerAnimation) this._centerAnimation.stop();
    this._centerAnimation = this.cy.animation({ center: { eles }, duration: 220, easing: 'ease-in-out-cubic' });
    this._centerAnimation.play();
  },

  centerGraphOnFact(factId) {
    if (!this.cy || !factId) return;
    const node = this.cy.getElementById(factId);
    if (node.length > 0) this.centerGraphOnElements(node);
  },

  centerGraphOnIntent(intentId) {
    if (!this.cy || !intentId) return;
    const edges = this.cy.edges(`[intentId="${intentId}"]`);
    if (edges.length === 0) return;
    this.centerGraphOnElements(edges.add(edges.sources()).add(edges.targets()));
  },

  // ========== Auto-fit & Animation ==========

  setupAutoFit() {
    this.teardownAutoFit();
    const container = document.getElementById('cy');
    if (!container || !this.cy) return;
    let fitTimer = null;
    this._resizeObserver = new ResizeObserver(() => {
      clearTimeout(fitTimer);
      fitTimer = setTimeout(() => {
        if (this.cy) {
          const clampedWidth = this.clampPanelWidth(this.sidePanelWidth);
          if (clampedWidth !== this.sidePanelWidth) {
            this.sidePanelWidth = clampedWidth;
            this.saveSidePanelWidth();
          }
          this.cy.resize();
          this.cy.fit(undefined, 50);
        }
      }, 200);
    });
    this._resizeObserver.observe(container);
  },

  teardownAutoFit() {
    if (this._resizeObserver) {
      this._resizeObserver.disconnect();
      this._resizeObserver = null;
    }
  },

  snapshotNodePositions() {
    const positions = new Map();
    if (!this.cy) return positions;
    this.cy.nodes().forEach(node => {
      positions.set(node.id(), { x: node.position('x'), y: node.position('y') });
    });
    return positions;
  },

  anchorPositionFromIds(nodeIds, previousPositions, offset = 36) {
    const anchors = [];
    for (const nodeId of nodeIds) {
      const existing = this.cy?.getElementById(nodeId);
      if (existing?.length) {
        anchors.push({ x: existing.position('x'), y: existing.position('y') });
        continue;
      }
      const previous = previousPositions.get(nodeId);
      if (previous) anchors.push(previous);
    }
    if (anchors.length === 0) return null;
    const center = anchors.reduce((acc, pos) => ({ x: acc.x + pos.x, y: acc.y + pos.y }), { x: 0, y: 0 });
    const avg = { x: center.x / anchors.length, y: center.y / anchors.length };
    return this.layoutDirection() === 'TB'
      ? { x: avg.x, y: avg.y + offset }
      : { x: avg.x + offset, y: avg.y };
  },

  initialPositionForNode(nodeData, previousPositions) {
    if (!this.project) return null;
    if (nodeData.intentId) {
      const previousPlaceholder = previousPositions.get(nodeData.id);
      if (previousPlaceholder) return previousPlaceholder;
      const intent = this.project.intents.find(item => item.id === nodeData.intentId);
      return intent ? this.anchorPositionFromIds(intent.from, previousPositions, 32) : null;
    }

    const producingIntent = this.project.intents.find(item => item.to === nodeData.id);
    if (!producingIntent) return null;
    const placeholderPosition = previousPositions.get(`_ph_${producingIntent.id}`);
    if (placeholderPosition) return placeholderPosition;
    return this.anchorPositionFromIds(producingIntent.from, previousPositions, 44);
  },

  fadeInFreshElement(element) {
    if (!element || element.length === 0) return;
    element.addClass('fresh');
    setTimeout(() => {
      if (!element.inside()) return;
      element.animate(
        { style: { opacity: 1 } },
        {
          duration: 500,
          complete: () => {
            if (!element.inside()) return;
            element.removeStyle('opacity');
          },
        },
      );
      element.removeClass('fresh');
    }, 30);
  },

  // ========== Intent Visual Helpers ==========

  intentDotClass(i) {
    if (i.to) return 'bg-teal-400';
    if (this.isBootstrapIntent(i)) return i.worker ? 'bg-orange-400' : 'bg-orange-200';
    return i.worker ? 'bg-amber-400' : 'bg-slate-300';
  },

  intentStatusClass(i) {
    if (i.to) return 'text-teal-600';
    if (this.isBootstrapIntent(i)) return i.worker ? 'text-orange-600' : 'text-orange-400';
    return i.worker ? 'text-amber-600' : 'text-slate-400';
  },

  intentStatusLabel(i) {
    if (i.to) return 'Concluded';
    if (this.isBootstrapIntent(i)) return i.worker ? 'Bootstrap Running' : 'Bootstrap Pending';
    return i.worker ? 'In Progress' : 'Unclaimed';
  },

  // ========== Panel Resize ==========

  startPanelResize(e) {
    e.currentTarget?.setPointerCapture?.(e.pointerId);
    this.isResizingPanel = true;
    this.onPanelResize(e);
  },

  onPanelResize(e) {
    if (!this.isResizingPanel) return;
    const rect = document.getElementById('graphLayout')?.getBoundingClientRect();
    if (!rect) return;
    this.sidePanelWidth = this.clampPanelWidth(rect.right - e.clientX);
  },

  stopPanelResize() {
    if (!this.isResizingPanel) return;
    this.isResizingPanel = false;
    this.saveSidePanelWidth();
  },

  clampPanelWidth(width) {
    const containerWidth = document.getElementById('graphLayout')?.getBoundingClientRect().width || window.innerWidth;
    const min = 260;
    const max = Math.max(min, containerWidth - 260);
    return Math.min(max, Math.max(min, width));
  },

  saveSidePanelWidth() {
    try {
      localStorage.setItem('asimon.sidePanelWidth', String(this.sidePanelWidth));
    } catch (e) {
      console.error(e);
    }
  },

  // ========== Local Preferences ==========

  isValidLayoutMode(mode) {
    return ['dagre_tb', 'dagre_lr', 'klay_tb', 'klay_lr', 'elk_tb', 'elk_lr'].includes(mode);
  },

  loadLocalPrefs() {
    try {
      const raw = localStorage.getItem('asimon.localPrefs');
      if (!raw) {
        this.localPrefs.actor_name = 'Human';
      } else {
        const parsed = JSON.parse(raw);
        if (typeof parsed.actor_name === 'string') this.localPrefs.actor_name = parsed.actor_name;
        if (typeof parsed.control_token === 'string') this.localPrefs.control_token = parsed.control_token;
        if (this.isValidLayoutMode(parsed.layout_mode)) {
          this.localPrefs.layout_mode = parsed.layout_mode;
        } else if (parsed.layout_dir === 'TB' || parsed.layout_dir === 'LR') {
          this.localPrefs.layout_mode = parsed.layout_dir === 'LR' ? 'dagre_lr' : 'dagre_tb';
        }
      }
      const rawPanelWidth = localStorage.getItem('asimon.sidePanelWidth');
      if (rawPanelWidth !== null) {
        const savedPanelWidth = Number(rawPanelWidth);
        if (Number.isFinite(savedPanelWidth)) this.sidePanelWidth = savedPanelWidth;
      }
    } catch (e) {
      console.error(e);
    }
    if (!this.localPrefs.actor_name.trim()) this.localPrefs.actor_name = 'Human';
    this.localPrefs.control_token = this.localPrefs.control_token.trim();
    if (!this.isValidLayoutMode(this.localPrefs.layout_mode)) this.localPrefs.layout_mode = 'dagre_tb';
    this.layoutMode = this.localPrefs.layout_mode;
  },

  saveLocalPrefs() {
    try {
      localStorage.setItem('asimon.localPrefs', JSON.stringify(this.localPrefs));
    } catch (e) {
      console.error(e);
    }
  },

  saveLocalSettings() {
    try {
      this.localPrefs.actor_name = this.actorName();
      this.localPrefs.layout_mode = this.isValidLayoutMode(this.localPrefs.layout_mode) ? this.localPrefs.layout_mode : 'dagre_tb';
      this.layoutMode = this.localPrefs.layout_mode;
      this.saveLocalPrefs();
      if (this.cy) this.cy.layout(this.layoutOpts()).run();
      this.showLocalPrefs = false;
      this.showToast('Local preferences saved');
    } catch(e) { this.showToast(e.message, 'error'); }
  },

  // ========== Project State ==========

  canActOnSelectedFacts() {
    return this.projectIsActive() && this.selectedFacts.length > 0 && !this.selectedFacts.includes('goal');
  },

  projectIsActive() {
    return !this.replay.active && this.project?.project?.status === 'active';
  },

  projectIsCompleted() {
    return this.project?.project?.status === 'completed';
  },

  projectCanWriteHints() {
    return !this.replay.active && ['active', 'stopped', 'completed'].includes(this.project?.project?.status);
  },

  countProjectsByStatus(status) {
    return this.projects.filter(project => project.status === status).length;
  },

  hasActiveProjects() {
    return this.projects.some(project => project.status === 'active');
  },

  // ========== Challenge & Tools ==========

  acceptedFlags() {
    const results = this.selectedChallengeDetail?.flag_results || [];
    const seen = new Set();
    return results.filter(result => {
      if (!result.accepted || !result.flag || seen.has(result.flag)) return false;
      seen.add(result.flag);
      return true;
    });
  },

  selectedIntentToolCalls() {
    const calls = this.selectedChallengeDetail?.tool_calls || [];
    const intentId = this.selectedIntentId();
    if (!intentId) return [];
    return calls.filter(call => call.intent_id === intentId);
  },

  challengeStatusClass(status) {
    const classes = {
      active: 'bg-amber-50 text-amber-700',
      completed: 'bg-teal-50 text-teal-700',
      failed: 'bg-rose-50 text-rose-600',
    };
    return classes[status] || 'bg-slate-100 text-slate-500';
  },

  toolCallSummaryText() {
    const calls = this.selectedIntentToolCalls();
    const blocked = calls.filter(call => !call.allowed || call.status === 'blocked').length;
    const intent = this.selectedIntentRecord();
    if (!intent) {
      return this.language === 'zh'
        ? '未选中行为边，工具调用不会全局混排显示'
        : 'No behavior edge selected; tool calls are not shown globally';
    }
    return this.language === 'zh'
      ? `${intent.id} 绑定 ${calls.length} 次 Claude Code 工具调用，${blocked} 次被拦截`
      : `${calls.length} Claude Code tool calls bound to ${intent.id}, ${blocked} blocked`;
  },

  openToolCallDetail(call) {
    if (!call) return;
    this.selectedToolCall = call;
    if (this.sideTab !== 'tools') this.sideTab = 'tools';
  },

  // ========== Misc Helpers ==========

  completedCycleClass(cycle) {
    if (!this.projectIsCompleted() || !cycle) return '';
    const normalized = ((Number(cycle) - 1) % 6) + 1;
    return Number.isFinite(normalized) ? `cycle-${normalized}` : '';
  },

  reasonBadgeText(reason, compact = false) {
    if (!reason) return '';
    if (compact) return `Reason · ${reason.worker}`;
    const trigger = reason.trigger ? ` (${reason.trigger})` : '';
    return `Reasoning · ${reason.worker}${trigger}`;
  },

  workingIntentBadgeText(count) {
    return `Exploring · ${count}`;
  },

  projectLabel(projectId, projectTitle) {
    return projectTitle ? `${projectId} - ${projectTitle}` : projectId;
  },

  deleteConfirmLabel() {
    return this.projectLabel(this.deleteConfirm.id, this.deleteConfirm.title);
  },

};
