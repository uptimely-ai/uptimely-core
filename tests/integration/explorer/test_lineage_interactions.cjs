const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const scriptDirectory = path.resolve(__dirname, '../../../src/uptimely/explorer_frontend/static/js');

for (const withSectionCount of [false, true]) {
	test(`catalog selects one function and updates its heading category (section count: ${withSectionCount})`, () => {
		const overview = { ...createElement(), id: 'overview' };
		const first = { ...createElement(), id: 'function-first' };
		const second = { ...createElement(), id: 'function-second' };
		first.dataset.functionCategory = 'Inputs';
		second.dataset.functionCategory = 'Outputs';
		const items = [overview, first, second];
		for (const item of items) {
			const heading = { ...createElement(), textContent: item.id };
			item.description = { ...createElement(), textContent: `${item.id} description <&>` };
			item.querySelector = selector => selector === '[data-function-description]'
				? (item === overview ? null : item.description)
				: selector === 'h2, h3' ? heading : null;
			item.contains = candidate => candidate === item;
		}
			const group = {
			...createElement(), id: 'functions-read',
			contains: item => item === first || item === second,
			querySelector: () => null,
		};
		const links = [overview, group, first, second].map(item => ({
			...createElement(), hash: `#${item.id}`,
			removeAttribute(name) { delete this.attributes[name]; },
		}));
		const panel = {
			dataset: { contextLabel: 'functions' },
			querySelectorAll: () => links,
		};
		const title = { ...createElement(), textContent: 'Functions' };
		const heading = createCatalogHeading('Functions', 'square-function');
		const count = withSectionCount ? createElement() : null;
		const description = { ...createElement(), textContent: 'Browse the function catalog.' };
		const document = {
			title: 'Spec functions',
			createElement: tag => ({ ...createElement(), tagName: tag }),
			getElementById: id => [overview, group, first, second].find(item => item.id === id)
				|| (id === 'catalog-context' ? panel : null),
			querySelector(selector) {
				if (selector === 'main h1 span') return title;
				if (selector === 'main h1') return heading;
				if (selector === '[data-section-count]') return count;
				if (selector === '[data-section-description]') return description;
				if (selector === '[data-dimension-label]') return null;
				throw new Error(`Unexpected selector: ${selector}`);
			},
			querySelectorAll(selector) {
				if (selector === 'main [data-context-item]') return items;
				if (selector === 'main [data-function-group]') return [group];
				if (selector === '.dimension-resolution-tree li > .dimension-resolution-card') return [];
				if (selector === '[data-profile-tabs]') return [];
				return links;
			},
		};
		const location = { hash: '#function-second' };
		const context = vm.createContext({
			document, location,
			history: { pushState(_state, _title, hash) { location.hash = hash; } },
			window: { scrollTo() {}, addEventListener() {} },
			requestAnimationFrame(callback) { callback(); },
			cancelAnimationFrame() {},
			AbortController,
		});
		vm.runInContext(
			fs.readFileSync(path.join(scriptDirectory, 'catalogs/catalog_navigation.js'), 'utf8')
				.replace('export function', 'function')
				+ '\ninitializeCatalog(new AbortController().signal);', context,
		);
		const assertSelected = (item, expectedTitle) => {
			assert.deepEqual(items.filter(candidate => !candidate.hidden), [item]);
			assert.equal(title.textContent, expectedTitle);
			const [categoryBadge] = heading.parentElement.children;
			assert.equal(categoryBadge.className, 'function-category-badge');
			assert.equal(categoryBadge.textContent, item === overview ? '' : item.dataset.functionCategory);
			assert.equal(categoryBadge.hidden, item === overview);
			assert.equal(group.hidden, item === overview);
			assert.equal(links.find(link => link.hash === `#${item.id}`)
				.attributes['aria-current'], 'location');
			if (count) assert.equal(count.hidden, item !== overview);
			assert.equal(description.textContent, item === overview
				? 'Browse the function catalog.' : item.description.textContent);
			assert.equal(description.hidden, false);
			if (item !== overview) assert.equal(item.description.hidden, true);
		};
		assertSelected(second, 'function-second');
		const click = link => link.listeners.click({ button: 0, preventDefault() {} });
		click(links[2]);
		assertSelected(first, 'function-first');
		click(links[1]);
		assertSelected(first, 'function-first');
		click(links[0]);
		assertSelected(overview, 'Functions');
		click(links[3]);
		assertSelected(second, 'function-second');
		click(links[0]);
		assertSelected(overview, 'Functions');
		assert.equal(document.title, 'Spec functions');
	});
}

for (const catalog of ['features', 'profiles']) {
test(`${catalog} selection displays its description in the section header`, () => {
	const resource = catalog === 'profiles' ? 'profile' : 'feature';
	const overview = { ...createElement(), id: 'overview' };
	const first = { ...createElement(), id: 'feature-first' };
	const second = { ...createElement(), id: 'feature-second' };
	const items = [overview, first, second];
	for (const item of items) {
		const heading = createCatalogHeading(item.id,
			item === first ? 'hash' : 'case-sensitive', item === first ? 'float' : 'string');
		item.description = item === overview
			? null : { ...createElement(), textContent: `${item.id} feature description` };
		item.querySelector = selector => selector === `[data-${resource}-description]`
			? item.description : selector === 'h2, h3' ? heading : null;
		item.contains = candidate => candidate === item;
	}
	const operator = { ...createElement(), id: 'operator-telemetry-read' };
	operator.scrollIntoView = () => { operator.scrolled = true; };
	operator.contains = candidate => candidate === operator;
	first.contains = candidate => candidate === first || candidate === operator;
	const links = items.map(item => ({
		...createElement(), hash: `#${item.id}`,
		removeAttribute(name) { delete this.attributes[name]; },
	}));
	const panel = {
		dataset: { contextLabel: catalog },
		querySelectorAll: () => links,
	};
	const title = { ...createElement(), textContent: 'Features' };
	const heading = createCatalogHeading('Features', 'variable');
	const description = { ...createElement(), textContent: '' };
	const document = {
		title: 'Spec features',
		createElement: tag => ({ ...createElement(), tagName: tag }),
		getElementById: id => [...items, operator].find(item => item.id === id)
			|| (id === 'catalog-context' ? panel : null),
		querySelector(selector) {
			if (selector === 'main h1 span') return title;
			if (selector === 'main h1') return heading;
			if (selector === '[data-section-count]') return null;
			if (selector === '[data-section-description]') return description;
			if (selector === '[data-dimension-label]') return null;
			throw new Error(`Unexpected selector: ${selector}`);
		},
		querySelectorAll(selector) {
			if (selector === 'main [data-context-item]') return items;
			if (selector === 'main [data-function-group]') return [];
			if (selector === '.dimension-resolution-tree li > .dimension-resolution-card') return [];
			if (selector === '[data-profile-tabs]') return [];
			return links;
		},
	};
	const location = { hash: catalog === 'profiles' ? '#operator-telemetry-read' : '#feature-first' };
	const context = vm.createContext({
		document, location,
		history: { pushState(_state, _title, hash) { location.hash = hash; } },
		window: { scrollTo() {}, addEventListener() {} },
		requestAnimationFrame(callback) { callback(); },
		cancelAnimationFrame() {},
		AbortController,
	});
	vm.runInContext(
		fs.readFileSync(path.join(scriptDirectory, 'catalogs/catalog_navigation.js'), 'utf8')
			.replace('export function', 'function')
			+ '\nvar controller = initializeCatalog(new AbortController().signal);', context,
	);
	assert.equal(title.textContent, 'feature-first');
	assert.equal(description.textContent, 'feature-first feature description');
	assert.equal(first.description.hidden, true);
	if (catalog === 'profiles') assert.equal(operator.scrolled, true);
	if (catalog === 'features') {
		assert.equal(heading.querySelector('[data-lucide]').attributes['data-lucide'], 'hash');
		assert.equal(heading.attributes.title, 'float');
	}

	links[2].listeners.click({ button: 0, preventDefault() {} });
	assert.equal(title.textContent, 'feature-second');
	assert.equal(description.textContent, 'feature-second feature description');
	assert.equal(second.description.hidden, true);
	if (catalog === 'features') {
		assert.equal(heading.querySelector('[data-lucide]').attributes['data-lucide'], 'case-sensitive');
		assert.equal(heading.attributes.title, 'string');
	}

	links[0].listeners.click({ button: 0, preventDefault() {} });
	assert.equal(title.textContent, 'Features');
	assert.equal(description.textContent.trim(), '');
	assert.equal(description.hidden, true);
	assert.equal(heading.querySelector('[data-lucide]').attributes['data-lucide'], 'variable');
	assert.equal(heading.attributes.title, undefined);
	if (catalog === 'profiles') {
		location.hash = '#operator-telemetry-read';
		context.controller.update();
		assert.equal(title.textContent, 'feature-first');
		assert.equal(first.hidden, false);
		assert.equal(second.hidden, true);
		assert.equal(operator.scrolled, true);
		assert.equal(links[1].attributes['aria-current'], 'location');
	}
});
}

test('dimension selection displays its description in the section header', () => {
	const overview = { ...createElement(), id: 'overview' };
	const dimension = { ...createElement(), id: 'dimension-machine' };
	const items = [overview, dimension];
	const dimensionDescription = { ...createElement(), textContent: 'Machine and production hierarchy' };
	for (const item of items) {
		const heading = { ...createElement(), textContent: item.id };
		item.querySelector = selector => selector === '[data-dimension-description]'
			? (item === overview ? null : dimensionDescription)
			: selector === 'h2, h3' ? heading : null;
		item.contains = candidate => candidate === item;
	}
	const links = items.map(item => ({
		...createElement(), hash: `#${item.id}`,
		removeAttribute(name) { delete this.attributes[name]; },
	}));
	const panel = {
		dataset: { contextLabel: 'dimensions' },
		querySelectorAll: () => links,
	};
	const title = { ...createElement(), textContent: 'Dimensions' };
	const heading = createCatalogHeading('Dimensions', 'axis-3d');
	const description = { ...createElement(), textContent: 'Inspect dimension resolutions, dataframe keys, and their parent relationships.' };
	const dimensionLabel = createElement();
	const document = {
		title: 'Spec dimensions',
		createElement: tag => ({ ...createElement(), tagName: tag }),
		getElementById: id => items.find(item => item.id === id)
			|| (id === 'catalog-context' ? panel : null),
		querySelector(selector) {
			if (selector === 'main h1 span') return title;
			if (selector === 'main h1') return heading;
			if (selector === '[data-section-count]') return null;
			if (selector === '[data-section-description]') return description;
			if (selector === '[data-dimension-label]') return dimensionLabel;
			throw new Error(`Unexpected selector: ${selector}`);
		},
		querySelectorAll(selector) {
			if (selector === 'main [data-context-item]') return items;
			if (selector === 'main [data-function-group]') return [];
			if (selector === '.dimension-resolution-tree li > .dimension-resolution-card') return [];
			if (selector === '[data-profile-tabs]') return [];
			return links;
		},
	};
	const location = { hash: '#dimension-machine' };
	const context = vm.createContext({
		document, location,
		history: { pushState(_state, _title, hash) { location.hash = hash; } },
		window: { scrollTo() {}, addEventListener() {} },
		requestAnimationFrame(callback) { callback(); },
		cancelAnimationFrame() {},
		AbortController,
	});
	vm.runInContext(
		fs.readFileSync(path.join(scriptDirectory, 'catalogs/catalog_navigation.js'), 'utf8')
			.replace('export function', 'function')
			+ '\ninitializeCatalog(new AbortController().signal);', context,
	);
	assert.equal(title.textContent, 'dimension-machine');
	assert.equal(description.textContent, 'Machine and production hierarchy');
	assert.equal(dimensionDescription.hidden, true);
	assert.equal(dimensionLabel.hidden, false);

	links[0].listeners.click({ button: 0, preventDefault() {} });
	assert.equal(title.textContent, 'Dimensions');
	assert.equal(dimensionLabel.hidden, true);
	assert.equal(description.textContent, 'Inspect dimension resolutions, dataframe keys, and their parent relationships.');
});

function loadLineageScript(context, filename) {
	let source = fs.readFileSync(path.join(scriptDirectory, filename), 'utf8');
	if (filename === 'rendering/shared_markup.js') {
		source = source.replace(/^export /gm, '');
		source += '\nglobalThis.dataTypeIconName = dataTypeIconName;\nglobalThis.ICONS = ICONS;\nglobalThis.grainRelationshipIcon = grainRelationshipIcon;';
	} else if (filename === 'lineage/lineage_config.js') {
		const exports = [...source.matchAll(/^export const (\w+)/gm)]
			.map(([, name]) => name);
		source = source.replace(/^export /gm, '');
		source += `\nglobalThis.LineageConfig = { ${exports.join(', ')} };`;
	} else if (filename === 'lineage/lineage_layout.js') {
		source = source.replace(
			/^import \{([^}]*?)\} from '\.\/lineage_config\.js';/m,
			'const {$1} = globalThis.LineageConfig;',
		);
		source = source.replace(
			/export \{([\s\S]*?)\};\s*$/,
			'globalThis.LineageLayout = {$1};',
		);
	} else if (filename === 'lineage/invocation_layout.js') {
		source = source.replace(
			/^import \{([^}]*?)\} from '\.\/lineage_config\.js';/m,
			'const {$1} = globalThis.LineageConfig;',
		).replace(
			/^import \{([^}]*?)\} from '\.\/lineage_layout\.js';/m,
			'const {$1} = globalThis.LineageLayout;',
		).replace(
			/^import \{([^}]*?)\} from '\.\.\/rendering\/shared_markup\.js';/m,
			'const {$1} = globalThis;',
		);
		const exports = [...source.matchAll(/^export function (\w+)/gm)].map(([, name]) => name);
		source = source.replace(/^export /gm, '');
		source += `\nglobalThis.InvocationLayout = { ${exports.join(', ')} };`;
	} else if (filename === 'lineage/lineage_components.js') {
		source = source.replace(
			/^import \{ dataTypeIconName \} from '\.\.\/rendering\/shared_markup\.js';/m,
			'const { dataTypeIconName } = globalThis;',
		);
		source = source.replace(
			/^import \* as LineageConfig from '\.\/lineage_config\.js';\nimport \* as LineageLayout from '\.\/lineage_layout\.js';/m,
			'const LineageConfig = globalThis.LineageConfig;\nconst LineageLayout = globalThis.LineageLayout;',
		);
		source = source.replace(
			/export \{ ExplorerLineage \};/,
			'globalThis.ExplorerLineage = ExplorerLineage;',
		);
	} else if (filename === 'lineage/lineage_view_controller.js') {
		source = source.replace(/^export function /gm, 'function ');
		source += '\nglobalThis.mountLineageViews = mountLineageViews;';
	} else if (filename === 'lineage/feature_projection.js') {
		source = source.replace(/^export function /gm, 'function ');
		source += '\nglobalThis.projectFeatureLineage = projectFeatureLineage;';
	} else if (filename === 'lineage/lineage_initializer.js') {
		source = source.replace(
			/^import \{ (?:ExplorerLineage|mountLineageViews) \} from '\.\/[^']+';\n/gm,
			'',
		);
		source = source.replace(/^export function /gm, 'function ');
		source += '\nglobalThis.initializeLineage = initializeLineage;';
	} else {
		source = source.replace(
			/^import \{([^}]*?)\} from '\.\.\/rendering\/shared_markup\.js';\n/m,
			'const {$1} = globalThis;\n',
		).replace(
			/^import \{([^}]*?)\} from '\.\/invocation_layout\.js';/m,
			'const {$1} = globalThis.InvocationLayout;',
		);
		source = source.replace(
			/^import \{ (?:ExplorerLineage|initializeLineage|mountLineageViews|projectFeatureLineage) \} from '\.\/[^']+';\n/gm,
			'',
		);
		const initializer = source.match(/export function (initialize\w+)/)?.[1];
		if (initializer) {
			source = source.replace('export function', 'function');
			source += `\n${initializer}(globalThis.viewController.signal);`;
		}
	}
	if (!context.viewController) context.viewController = new AbortController();
	vm.runInContext(`{\n${source}\n}`, context, { filename });
}

function loadLineageDependencies(context) {
	for (const script of [
		'rendering/shared_markup.js',
		'lineage/lineage_config.js', 'lineage/lineage_layout.js',
		'lineage/invocation_layout.js',
		'lineage/lineage_components.js', 'lineage/lineage_initializer.js',
		'lineage/feature_projection.js',
	]) {
		loadLineageScript(context, script);
	}
}

function createCatalogHeading(textContent, iconName, type = null) {
	const heading = { ...createElement(), textContent, focus() {}, parentElement: createElement() };
	const attach = icon => {
		heading.icon = icon;
		icon.replaceWith = attach;
	};
	attach({ ...createElement(), attributes: { 'data-lucide': iconName } });
	heading.querySelector = selector => {
		if (selector === '[data-lucide]') return heading.icon;
		if (selector === '.typed-name') return type === null ? null : { title: type };
		return null;
	};
	return heading;
}

function createElement() {
	return {
		clientWidth: 1200, clientHeight: 800, hidden: false, textContent: '',
		children: [],
		listeners: {}, attributes: {}, dataset: {},
		classList: { toggle() {} }, style: { setProperty() {} },
		addEventListener(name, callback) { this.listeners[name] = callback; },
		setAttribute(name, value) { this.attributes[name] = value; },
		removeAttribute(name) { delete this.attributes[name]; },
		cloneNode() { return { ...createElement(), attributes: { ...this.attributes } }; },
		append(...children) { this.children.push(...children); },
		replaceChildren(...children) { this.children = children; }, remove() {},
	};
}

test('node details render icon-led sections, safe complete values, links, and an empty state', () => {
	const panel = createElement();
	const iconRoots = [];
	const context = vm.createContext({
		document: { createElement: tag => ({ ...createElement(), tagName: tag }) },
		lucide: { createIcons: options => iconRoots.push(options.root) },
		panel,
	});
	loadLineageDependencies(context);
	vm.runInContext(`
		ExplorerLineage.showDetails(panel, '<Selected feature>', [
			{ title: 'Definition', icon: 'sigma', rows: [
				['Feature ID', '<script>' + 'long-id'.repeat(100)],
				['Data type', 'float', 'float'],
				['Owning operator', 'Calculate', null, '?view=profiles#operator-readings-calculate'],
			] },
			{ title: 'Empty section', icon: 'info', rows: [] },
		], 'Logical dependencies only.', { kind: 'Feature', icon: 'hash', color: '#abcdef' });
	`, context);
	const [header, section, note] = panel.children;
	assert.equal(header.className, 'lineage-details-header');
	assert.equal(header.children[0].attributes['data-lucide'], 'hash');
	assert.equal(header.children[1].children[1].textContent, '<Selected feature>');
	assert.equal(section.tagName, 'section');
	assert.equal(section.attributes['aria-label'], 'Definition');
	const rows = section.children[1].children;
	assert.equal(section.children[1].tagName, 'dl');
	assert.equal(rows[0].children[0].tagName, 'dt');
	assert.equal(rows[0].children[1].tagName, 'dd');
	assert.equal(rows[0].children[1].children[0].textContent, '<script>' + 'long-id'.repeat(100));
	assert.equal(rows[1].children[1].children[0].attributes['data-lucide'], 'hash');
	assert.equal(rows[2].children[1].children[0].href, '?view=profiles#operator-readings-calculate');
	assert.equal(note.className, 'lineage-details-note');
	assert.equal(note.children[0].attributes['data-lucide'], 'info');
	assert.equal(note.children[1].textContent, 'Logical dependencies only.');
	assert.deepEqual(iconRoots, [panel]);
	vm.runInContext(`ExplorerLineage.showDetails(panel, 'No node selected', [], 'Select a node.');`, context);
	assert.equal(panel.children.length, 2);
	assert.equal(panel.children[0].className, 'lineage-details-empty');
	assert.equal(panel.children[1].className, 'lineage-details-hint');
	assert.equal(iconRoots.length, 2);
});

function createGraph(dimension) {
	const properties = new Map();
	const objects = new Map();
	const fitCalls = [];
	const forces = new Map();
	const calls = new Map();
	let graph;
	const render = () => {
		objects.clear();
		for (const node of properties.get('graphData')?.nodes || []) {
			if (dimension === '3d') objects.set(node.id, properties.get('nodeThreeObject')(node));
		}
	};
	graph = new Proxy({ properties, objects, fitCalls, forces, calls }, {
		get(target, key) {
			if (key in target) return target[key];
			if (['pauseAnimation', 'resumeAnimation', '_destructor'].includes(key)) return () => {
				calls.set(key, (calls.get(key) || 0) + 1);
				return graph;
			};
			// force-graph 1.52 has no refresh method; 3d-force-graph does.
			if (key === 'refresh') return dimension === '3d' ? render : undefined;
			if (key === 'zoomToFit') return (...args) => {
				fitCalls.push(args);
				return graph;
			};
			if (key === 'd3Force') return name => {
				if (!forces.has(name)) forces.set(name, {
					strength(value) { this.strengthValue = value; return this; },
					distanceMax(value) { this.distanceMaxValue = value; return this; },
					distance(value) { this.distanceValue = value; return this; },
				});
				return forces.get(name);
			};
			return (...args) => {
				if (!args.length) return properties.get(key);
				properties.set(key, args[0]);
				properties.set(`${key}Arguments`, args);
				if (key === 'graphData') {
					const data = args[0];
					for (const link of data.links) {
						link.source = data.nodes.find(node => node.id === link.source);
						link.target = data.nodes.find(node => node.id === link.target);
					}
					render();
				}
				return graph;
			};
		},
	});
	return graph;
}

for (const filename of ['lineage/feature_lineage.js', 'lineage/invocation_lineage.js']) {
	test(`${filename}: 3D clicks highlight both directions after creating the 2D view`, () => {
		const elements = new Map();
		const element = id => {
			if (!elements.has(id)) elements.set(id, createElement());
			return elements.get(id);
		};
		const buttons = ['2d', '3d'].map(dimension => {
			const button = createElement();
			button.dataset.dimension = dimension;
			return button;
		});
		element('graph-data').textContent = JSON.stringify({
			nodes: ['before', 'selected', 'after', 'unrelated'].map((id, index) => ({
				id, label: id, label_lines: [id], stage: index + 1,
				function_id: id, role: 'compute', result: 'fragment', function_returns: 'dataframe',
				execution_form: 'compute', binding_roles: ['compute'], grain_relationships: [],
				entity: 'test', profile_id: id,
				profile_name: ({ before: 'Before', selected: 'Selected Profile', after: 'After', unrelated: 'Unrelated' })[id],
			})),
			links: [
				{ source: 'before', target: 'selected' },
				{ source: 'selected', target: 'after' },
			],
		});
		element('lineage-style').textContent = JSON.stringify({
			function_colors: { read: '#abcdef' }, link_width: 0.5, link_color: '#8fa3b5',
			feature_node_size: 5, function_node_size: 12, node_rel_size: 5, node_resolution: 12,
			link_distance: 30, charge_strength: -75, charge_distance_max: 110,
			arrow_length: 4, arrow_rel_pos: 1,
		});
		const graphs = new Map();
		let disconnected = false;
		const iconCanvas = {
			save() {}, restore() {}, translate() {}, scale() {}, stroke() {},
		};
		const context = vm.createContext({
			document: {
				getElementById: element,
				createElement: tag => tag === 'canvas'
					? { getContext: () => iconCanvas } : createElement(),
				querySelectorAll: selector => selector === '[data-dimension]' ? buttons : [],
			},
			window: {
				addEventListener() {},
				location: { href: 'https://example.test/?view=lineage' },
				history: { pushState() {} },
			},
			URL,
			ResizeObserver: class { observe() {} disconnect() { disconnected = true; } },
			console,
			Path2D: class { constructor(path) { this.path = path; } },
			lucide: { createIcons() {}, icons: {
				Braces: [['path', { d: 'M1 2' }]],
				Database: [['path', { d: 'M1 2' }]],
				ArrowUpRight: [['path', { d: 'M1 2' }]],
				SquareFunction: [['path', { d: 'M1 2' }]],
				Sigma: [['path', { d: 'M1 2' }]],
			} },
			SpriteText: class {
				constructor(text) {
					this.text = text;
					this.scale = { x: text.length };
					this.position = { set(x, y, z) { this.x = x; this.y = y; this.z = z; } };
				}
			},
			ForceGraph: () => () => {
				const graph = createGraph('2d');
				graphs.set('2d', graph);
				return graph;
			},
			ForceGraph3D: () => () => {
				const graph = createGraph('3d');
				graphs.set('3d', graph);
				return graph;
			},
			THREE: {
				CanvasTexture: class {},
				SpriteMaterial: class {},
				Sprite: class {
					constructor() {
						this.position = { set() {} };
						this.scale = { set() {} };
					}
				},
				Group: class {
					constructor() { this.children = []; }
					add(child) {
						this.children.push(child);
						if (child.isMesh) {
							this.material = child.material;
							this.geometry = child.geometry;
							this.scale = child.scale;
						}
					}
					traverse(callback) { this.children.forEach(child => callback(child)); }
				},
				MeshLambertMaterial: class {
					constructor({ color }) {
						this.color = { value: color, set(value) { this.value = value; } };
					}
				},
				SphereGeometry: class {
					constructor(radius, widthSegments, heightSegments) {
						this.parameters = { radius, widthSegments, heightSegments };
					}
				},
				OctahedronGeometry: class {},
				Mesh: class {
					constructor(geometry, material) {
						this.isMesh = true;
						this.geometry = geometry;
						this.material = material;
						this.scale = { setScalar(value) { this.value = value; } };
					}
					traverse(callback) { callback(this); }
				},
			},
		});
		loadLineageDependencies(context);
		loadLineageScript(context, 'lineage/lineage_view_controller.js');
		vm.runInContext(`
			const renderDetails = ExplorerLineage.showDetails;
			ExplorerLineage.showDetails = (panel, title, sections, ...rest) => {
				panel.sections = sections;
				panel.rows = sections.flatMap(section => section.rows);
				renderDetails(panel, title, sections, ...rest);
			};
		`, context);
		loadLineageScript(context, filename);
		buttons[1].listeners.click();
		assert.equal(buttons[1].attributes['aria-pressed'], 'true');
		const graph = graphs.get('3d');
		assert.equal(graph.forces.get('link').distanceValue, 30);
		assert.equal(graph.forces.get('charge').strengthValue, -75);
		assert.equal(graph.forces.get('charge').distanceMaxValue, 110);
		assert.equal(graph.properties.get('nodeRelSize'), 5);
		assert.equal(graph.properties.get('nodeResolution'), 12);
		const arrowLength = graph.properties.get('linkDirectionalArrowLength');
		assert.equal(typeof arrowLength === 'function' ? arrowLength({ source: 'before', target: 'selected' }) : arrowLength,
			filename === 'lineage/invocation_lineage.js' ? 3.4 : 4);
		assert.equal(graph.properties.get('linkDirectionalArrowRelPos'), 1);
		for (const [id, object] of graph.objects) {
			assert.deepEqual(object.geometry.parameters, {
				radius: 5, widthSegments: 16, heightSegments: 12,
			});
			assert.equal(object.children[1].text, id);
			assert.equal(object.children[1].position.y, 14);
			assert.equal(object.material.color.value, filename === 'lineage/invocation_lineage.js' ? '#9fb3c3' : {
				before: '#2dd4bf', selected: '#fb7185', after: '#ff9f43', unrelated: '#a78bfa',
			}[id]);
		}
		assert.equal(element('dataset-legend').children[0].textContent, 'After');
		assert.equal(
			typeof vm.runInContext('ExplorerLineage.humanizeDatasetName', context),
			'undefined',
		);
		const node = graph.properties.get('graphData').nodes[1];
		graph.properties.get('onNodeClick')(node);
		if (filename === 'lineage/invocation_lineage.js') {
			assert.deepEqual(
				Array.from(element('invocation-node-details').sections, section => section.title),
				['Invocation', 'Arguments', 'Profile', 'Data flow', 'Connections'],
			);
			assert.deepEqual(
				Array.from(element('invocation-node-details').sections
					.find(section => section.title === 'Profile').rows, row => Array.from(row)),
				[['Name', 'Selected Profile'], ['Profile ID', 'selected']],
			);
		}
		const highlightedColors = filename === 'lineage/invocation_lineage.js'
			? ['#9fb3c3', '#9fb3c3', '#9fb3c3', '#46545f']
			: ['#2dd4bf', '#fb7185', '#ff9f43', '#46545f'];
		assert.deepEqual(
			[...graph.properties.get('graphData').nodes].map(graph.properties.get('nodeColor')),
			highlightedColors,
		);
		assert.deepEqual(
			[...graph.objects.values()].map(object => object.material.color.value),
			highlightedColors,
		);
		for (const link of graph.properties.get('graphData').links) {
			assert.equal(graph.properties.get('linkColor')(link), '#67e8f9');
			assert.equal(graph.properties.get('linkWidth')(link), 1.5);
		}
		const graph2D = graphs.get('2d');
		const nodes2D = graph2D.properties.get('graphData').nodes;
		assert.deepEqual([...nodes2D].map(node => node.cardWidth), [112, 116, 112, 124]);
		assert.ok(nodes2D.every(node => node.cardHeight === 38));
		assert.ok(nodes2D[0].x < nodes2D[1].x && nodes2D[1].x < nodes2D[2].x);
		assert.equal(new Set(nodes2D.map(node => node.y)).size, 4);
		assert.deepEqual(graph2D.properties.get('centerAtArguments'),
			[filename === 'lineage/invocation_lineage.js' ? 18 : 0,
				filename === 'lineage/invocation_lineage.js' ? -24 : 0, 600]);
		assert.ok(graph2D.properties.get('zoom') > 0);
		const rectangles = [];
		const labels = [];
		const fills = [];
		const strokes = [];
		const iconStrokes = [];
		const canvas = {
			save() {}, restore() {}, beginPath() {},
			translate() {}, scale() {},
			roundRect(...args) { rectangles.push(args); },
			fill() { fills.push(this.fillStyle); },
			stroke(path) {
				(path ? iconStrokes : strokes).push([this.strokeStyle, this.lineWidth]);
			},
			fillText(...args) { labels.push([...args, this.fillStyle, this.font]); },
		};
		const selected2D = nodes2D[1];
		graph2D.properties.get('nodeCanvasObject')(selected2D, canvas);
		const left = selected2D.x - selected2D.cardWidth / 2;
		assert.deepEqual(rectangles[0], [
			left,
			selected2D.y - selected2D.cardHeight / 2,
			selected2D.cardWidth,
			selected2D.cardHeight,
			12,
		]);
		assert.equal(rectangles.length, 1);
		assert.deepEqual(iconStrokes, [['#e8edf2', 2]]);
		assert.deepEqual(strokes, [['#f8d66d', 3]]);
		assert.deepEqual(fills, filename === 'lineage/invocation_lineage.js'
			? ['#1a2732'] : ['#172a35']);
		assert.deepEqual(labels, [[
			'selected', left + 34, selected2D.y, 70, '#e8edf2', '600 12px "DM Sans", sans-serif',
		]]);
		rectangles.length = labels.length = fills.length = strokes.length = 0;
		graph2D.properties.get('nodeCanvasObject')(nodes2D[3], canvas);
		assert.deepEqual(strokes, [['#46545f', 1.5]]);
		assert.deepEqual(fills, ['#121c24']);
		if (filename === 'lineage/feature_lineage.js') {
			assert.deepEqual(iconStrokes.at(-1), ['rgba(232, 237, 242, .3)', 2]);
		}
		assert.equal(labels[0][4], 'rgba(232, 237, 242, .3)');
		for (const link of graph2D.properties.get('graphData').links) {
			assert.equal(graph2D.properties.get('linkColor')(link), '#67e8f9');
		}

		buttons[0].listeners.click();
		assert.equal(buttons[0].attributes['aria-pressed'], 'true');
		buttons[1].listeners.click();
		assert.equal(graph.objects.get('selected').material.color.value, highlightedColors[1]);
		graph.properties.get('onNodeClick')(graph.properties.get('graphData').nodes[3]);
		assert.deepEqual(
			[...graph.objects.values()].map(object => object.material.color.value),
			['#46545f', '#46545f', '#46545f',
				filename === 'lineage/invocation_lineage.js' ? '#9fb3c3' : '#a78bfa'],
		);
		for (const link of graph.properties.get('graphData').links) {
			assert.equal(graph.properties.get('linkColor')(link), '#46545f');
			assert.equal(graph.properties.get('linkWidth')(link),
				filename === 'lineage/invocation_lineage.js' ? 0.425 : 0.5);
		}
		for (const [index, dimension] of ['2d', '3d'].entries()) {
			graph.properties.get('onNodeClick')(node);
			buttons[index].listeners.click();
			const activeGraph = graphs.get(dimension);
			const fitCount = activeGraph.fitCalls.length;
			element('reset-lineage').listeners.click();
			if (dimension === '2d') {
				assert.deepEqual(activeGraph.properties.get('centerAtArguments'),
					[filename === 'lineage/invocation_lineage.js' ? 18 : 0,
						filename === 'lineage/invocation_lineage.js' ? -24 : 0, 600]);
			} else {
				assert.equal(activeGraph.fitCalls.length, fitCount + 1);
				assert.equal(activeGraph.fitCalls.at(-1)[0], 600);
			}
			assert.equal(buttons[index].attributes['aria-pressed'], 'true');
			for (const viewGraph of graphs.values()) {
				for (const link of viewGraph.properties.get('graphData').links) {
					assert.equal(viewGraph.properties.get('linkColor')(link), '#8fa3b5');
					assert.equal(viewGraph.properties.get('linkWidth')(link),
						filename === 'lineage/invocation_lineage.js' && viewGraph === graph ? 0.425 : 0.5);
				}
			}
			assert.ok([...graph.objects.values()].every(object => object.scale.value === undefined));
			assert.deepEqual([...graph.objects.values()].map(object => object.material.color.value),
				filename === 'lineage/invocation_lineage.js'
					? ['#9fb3c3', '#9fb3c3', '#9fb3c3', '#9fb3c3']
					: ['#2dd4bf', '#fb7185', '#ff9f43', '#a78bfa']);
			const details = element(filename === 'lineage/feature_lineage.js'
				? 'node-details' : 'invocation-node-details');
			assert.equal(details.rows.length, 0);
			for (const node2D of nodes2D) {
				strokes.length = 0;
				graph2D.properties.get('nodeCanvasObject')(node2D, canvas);
				assert.equal(strokes[0][0], filename === 'lineage/invocation_lineage.js'
					? '#9fb3c3' : node2D.datasetColor);
				assert.equal(strokes[0][0], graph.objects.get(node2D.id).material.color.value);
			}
			buttons[1 - index].listeners.click();
			assert.ok([...graph.objects.values()].every(object => object.scale.value === undefined));
		}
		graph2D.zoom(2.5);
		const fits3D = graph.fitCalls.length;
		buttons[1].listeners.click();
		buttons[0].listeners.click();
		assert.equal(graph2D.properties.get('zoom'), 2.5);
		assert.equal(graph.fitCalls.length, fits3D);
		node.is_operator = filename === 'lineage/feature_lineage.js';
		node.function_returns = 'any';
		node.features = ['result'];
		node.feature = 'result';
		node.input_features = ['source'];
		graph.properties.get('onNodeClick')(node);
		const details = element(filename === 'lineage/feature_lineage.js'
			? 'node-details' : 'invocation-node-details');
		assert.ok(details.rows.some(([label]) => label === (
			filename === 'lineage/feature_lineage.js' ? 'Declared logical outputs' : 'Declared feature outputs'
		)));
		node.function_returns = 'dataframe';
		graph.properties.get('onNodeClick')(node);
		assert.equal(details.children[0].children[1].children[1].textContent, 'selected');
		assert.ok(details.rows.some(([label]) => label === 'Produces'));
		assert.ok(!details.rows.some(([label]) => label === 'Declared inputs'));
		context.viewController.abort();
		assert.equal(disconnected, true);
		assert.equal(graph.calls.get('_destructor'), 1);
		assert.equal(graph2D.calls.get('_destructor'), 1);
		const pauses = graph.calls.get('pauseAnimation');
		context.viewController.abort();
		assert.equal(graph.calls.get('pauseAnimation'), pauses);
	});
}

test('shared card sizing preserves width bounds', () => {
	const context = vm.createContext({});
	loadLineageDependencies(context);
	const dimensions = vm.runInContext(`
		const nodes = ['a', 'selected', 'x'.repeat(100)]
			.map((label, index) => ({ id: String(index), label, profile_id: 'test' }));
		ExplorerLineage.prepareLineageLayout({ nodes, links: [] }, () => 0, node => node.label);
		nodes.map(node => [node.cardWidth, node.cardHeight]);
	`, context);
	assert.deepEqual(Array.from(dimensions, value => Array.from(value)), [
		[112, 38], [116, 38], [280, 38],
	]);
});

function lineageLayout(filename, nodes, links) {
	const graph = createGraph('2d');
	let view;
	const container = createElement();
	const elements = new Map();
	const element = id => {
		if (!elements.has(id)) elements.set(id, createElement());
		return elements.get(id);
	};
	element('graph-data').textContent = JSON.stringify({ nodes, links });
	element('lineage-style').textContent = JSON.stringify({
		link_color: '#8fa3b5', function_color: '#abcdef',
		function_colors: { read: '#abcdef', merge: '#facc15' },
	});
	const context = vm.createContext({
		document: { getElementById: element, createElement },
		Path2D: class { constructor(path) { this.path = path; } },
		lucide: { icons: {
			Table2: [['path', { d: 'table-icon' }]],
			Layers2: [['path', { d: 'profile-icon' }]],
		} },
		ForceGraph: () => () => graph,
		performance: { now: () => 1100 },
		mountLineageViews(data, create2D) { view = create2D(container, data, () => {}); },
	});
	loadLineageDependencies(context);
	loadLineageScript(context, filename);
	const rectangles = [];
	const labels = [];
	const paths = [];
	const strokes = [];
	const icons = [];
	const iconColors = [];
	const canvas = {
		save() {}, restore() {}, fill() {}, closePath() {},
		roundRect() {},
		translate() {}, scale() {},
		beginPath() { paths.push([]); },
		stroke(path) {
			strokes.push(this.strokeStyle);
			if (path) {
				icons.push(path.path);
				iconColors.push(this.strokeStyle);
			}
		},
		moveTo(x, y) { paths.at(-1).push([x, y]); },
		lineTo(x, y) { paths.at(-1).push([x, y]); },
		arc(...values) { assert.ok(values.every(Number.isFinite)); },
		fillRect(...values) { rectangles.push(values); },
		fillText(...values) { labels.push(values); },
	};
	graph.properties.get('onRenderFramePre')(canvas, 1);
	return {
		graph, view, container, nodes: graph.properties.get('graphData').nodes,
		rectangles, icons, iconColors, labels: labels.filter(label => !/^Stage \d+$/.test(label[0])
			&& !['Dataset', 'Dataset ready', 'Selected outputs ready', 'No dataset produced'].includes(label[0])),
		markerLabels: labels.filter(label =>
			['Dataset', 'Dataset ready', 'Selected outputs ready', 'No dataset produced'].includes(label[0])),
		stageLabels: labels.filter(label => /^Stage \d+$/.test(label[0])), paths, strokes, canvas,
	};
}

for (const filename of ['lineage/feature_lineage.js', 'lineage/invocation_lineage.js']) {
	test(`${filename}: dataset lanes preserve global ranks and deterministic connectivity ordering`, () => {
		const nodes = [
			{ id: 'a', profile_id: 'a_source', profile_name: 'Source profile', stage: 1 },
			{ id: 'z', profile_id: 'a_source', profile_name: 'Source profile', stage: 1 },
			{ id: 'a_operator', profile_id: 'z_output', profile_name: 'Output profile', stage: 2 },
			{ id: 'z_operator', profile_id: 'z_output', profile_name: 'Output profile', stage: 2 },
			{ id: 'result', profile_id: 'a_source', profile_name: 'Source profile', stage: 3 },
			{ id: 'other', profile_id: 'b_isolated', profile_name: 'Isolated profile', stage: 1 },
			{ id: 'missing', stage: 1 },
		].map(node => ({ ...node, label: node.id, function_id: node.id, role: 'compute' }));
		const links = [
			{ source: 'a', target: 'z_operator' },
			{ source: 'z', target: 'a_operator' },
			{ source: 'a_operator', target: 'result' },
			{ source: 'z_operator', target: 'result' },
		];
		const layout = lineageLayout(filename, nodes, links);
		const datasetOrder = ['a_source', 'z_output', 'b_isolated', 'Unassigned'];
		assert.deepEqual(layout.labels.map(label => label[0]), [
			'Source profile', 'Output profile', 'Isolated profile', 'Unassigned',
		]);
		layout.labels.forEach((label, index) => {
			const [left, top, width] = layout.rectangles[index];
			if (filename === 'lineage/invocation_lineage.js') {
				assert.ok(label[1] < left, 'Profile names sit outside the stage grid');
				assert.ok(label[2] > top && label[2] < top + layout.rectangles[index][3]);
			} else {
				assert.ok(label[1] < left, 'Profile names sit outside the swim lanes');
				assert.equal(label[2], top + layout.rectangles[index][3] / 2);
				assert.ok(label[1] + label[3] <= left);
			}
		});
		if (filename === 'lineage/feature_lineage.js') {
			assert.ok(layout.icons.includes('profile-icon'), 'Profile icons render beside swim-lane names');
			assert.deepEqual(layout.icons.flatMap((icon, index) =>
				icon === 'profile-icon' ? [layout.iconColors[index]] : []),
			layout.labels.map(([name]) => layout.nodes.find(node =>
				(node.profile_name || node.profile_id || 'Unassigned') === name)?.datasetColor));
		}
		const byId = new Map(layout.nodes.map(node => [node.id, node]));
		assert.equal(byId.get('a').rank, 0);
		assert.equal(byId.get('z_operator').rank, 1);
		assert.equal(byId.get('result').rank, 2);
		assert.equal(byId.get('missing').x, byId.get('a').x);
		assert.ok(byId.get('z_operator').y < byId.get('a_operator').y);
		for (const link of layout.graph.properties.get('graphData').links) {
			assert.ok(link.source.x + link.source.cardWidth / 2 < link.target.x - link.target.cardWidth / 2);
			layout.paths.length = 0;
			layout.graph.properties.get('linkCanvasObject')(link, layout.canvas, 1);
			assert.ok(layout.paths[0].flat().every(Number.isFinite));
		}
		for (const node of layout.nodes) {
			const laneIndex = datasetOrder.indexOf(node.profile_id);
			const [left, top, width, height] = layout.rectangles[laneIndex];
			assert.ok(node.x - node.cardWidth / 2 >= left);
			assert.ok(node.x + node.cardWidth / 2 <= left + width);
			assert.ok(node.y - node.cardHeight / 2 > top + 36);
			assert.ok(node.y + node.cardHeight / 2 < top + height);
			assert.equal(node.x, node.fx);
			assert.equal(node.y, node.fy);
		}
		const shuffled = lineageLayout(filename, [...nodes].reverse(), [...links].reverse());
		assert.deepEqual(
			[...layout.nodes].map(node => [node.id, node.x, node.y]).sort(),
			[...shuffled.nodes].map(node => [node.id, node.x, node.y]).sort(),
		);
	});

	test(`${filename}: long-edge routes avoid intervening cards`, () => {
		const nodes = ['start', 'middle', 'end'].map((id, index) => ({
			id, label: id, function_id: id, stage: index + 1, profile_id: 'shared',
		}));
		const layout = lineageLayout(filename, nodes, [
			{ source: 'start', target: 'middle' },
			{ source: 'middle', target: 'end' },
			{ source: 'start', target: 'end' },
		]);
		for (const link of layout.graph.properties.get('graphData').links) {
			layout.paths.length = 0;
			layout.graph.properties.get('linkCanvasObject')(link, layout.canvas, 1);
			const route = layout.paths[0];
			assert.ok(route.flat().every(Number.isFinite));
			if (link.target.rank - link.source.rank === 1) {
				assert.equal(route.length, 2);
				continue;
			}
			assert.ok(route.length > 2);
			const middle = layout.nodes.find(node => node.id === 'middle');
			for (let index = 1; index < route.length; index++) {
				for (let step = 0; step <= 100; step++) {
					const t = step / 100;
					const x = route[index - 1][0] * (1 - t) + route[index][0] * t;
					const y = route[index - 1][1] * (1 - t) + route[index][1] * t;
					assert.equal(
						x > middle.x - middle.cardWidth / 2 && x < middle.x + middle.cardWidth / 2
							&& y > middle.y - middle.cardHeight / 2 && y < middle.y + middle.cardHeight / 2,
						false,
					);
				}
			}
		}
	});

	test(`${filename}: empty and unassigned graphs fit headers and gutters`, () => {
		const empty = lineageLayout(filename, [], []);
		assert.deepEqual(empty.rectangles, []);
		assert.deepEqual(empty.labels, []);
		empty.view.fit();
		assert.ok(Number.isFinite(empty.graph.properties.get('zoom')));
		const layout = lineageLayout(filename, [{
			id: 'one', label: 'One', function_id: 'One', stage: 1,
		}], []);
		assert.deepEqual(layout.labels.map(label => label[0]), ['Unassigned']);
		if (filename === 'lineage/invocation_lineage.js') {
			assert.deepEqual(layout.markerLabels.map(label => label[0]), ['Dataset', 'No dataset produced']);
		}
		assert.equal(layout.nodes[0].profile_id, 'Unassigned');
		const [left, top, width, height] = layout.rectangles[0];
		const assertFits = () => {
			const zoom = layout.graph.properties.get('zoom');
			const headerHeight = filename === 'lineage/invocation_lineage.js' ? 48 : 0;
			assert.ok(zoom > 0);
			assert.ok(width * zoom <= layout.container.clientWidth - 160);
			assert.ok((height + headerHeight) * zoom <= layout.container.clientHeight - 160);
			assert.equal(left + width / 2,
				filename === 'lineage/invocation_lineage.js' ? 0 : layout.nodes[0].x);
			assert.equal(top + height / 2, 0);
		};
		layout.graph.properties.get('onEngineStop')();
		assertFits();
		assert.equal(layout.graph.properties.get('centerAtArguments')[2], 0);
		layout.view.fit();
		assertFits();
		assert.equal(layout.graph.properties.get('centerAtArguments')[2], 600);
		layout.container.clientWidth = 640;
		layout.container.clientHeight = 480;
		layout.view.resize();
		assertFits();
	});
}

test('invocation lanes use execution stages, not inferred dependency depths', () => {
	const layout = lineageLayout('lineage/invocation_lineage.js', [
		{ id: 'first', function_id: 'same_function', profile_id: 'a', stage: 1 },
		{ id: 'later', function_id: 'same_function', profile_id: 'b', stage: 4 },
		{ id: 'last', function_id: 'last', profile_id: 'a', stage: 7 },
	], [
		{ source: 'first', target: 'later' },
		{ source: 'later', target: 'last' },
	]);
	assert.deepEqual([...layout.nodes].map(node => node.rank), [0, 3, 6]);
	assert.deepEqual(layout.stageLabels.map(label => label[0]), ['Stage 1', 'Stage 4', 'Stage 7']);
	layout.stageLabels.forEach((label, index) => {
		assert.equal(label[1], layout.nodes[index].x);
		assert.ok(label[2] < layout.rectangles[0][1]);
	});
	assert.ok(layout.nodes[0].x < layout.nodes[1].x && layout.nodes[1].x < layout.nodes[2].x);
	for (const link of layout.graph.properties.get('graphData').links) {
		layout.graph.properties.get('linkCanvasObject')(link, layout.canvas, 1);
		assert.ok(layout.paths.every(route => route.flat().every(Number.isFinite)));
	}
});

test('fragment assembly edges use merge operator-label styling', () => {
	const layout = lineageLayout('lineage/invocation_lineage.js', [
		{ id: 'compute', label: 'Read values', function_id: 'read', role: 'compute', profile_id: 'data', stage: 1 },
		{ id: 'merge', label: 'Join values', function_id: 'join', role: 'merge', profile_id: 'data', stage: 2 },
	], [{ source: 'compute', target: 'merge', dependency_type: 'fragment' }]);
	const link = layout.graph.properties.get('graphData').links[0];

	layout.graph.properties.get('linkCanvasObject')(link, layout.canvas, 1);

	assert.equal(layout.strokes.at(-1), '#facc15');
});

test('invocation stage columns span dataset rows and contain their cards', () => {
	const layout = lineageLayout('lineage/invocation_lineage.js', [
		{ id: 'a', function_id: 'a', profile_id: 'first', stage: 1 },
		{ id: 'b', function_id: 'long_function_name', profile_id: 'second', stage: 1 },
		{ id: 'c', function_id: 'c', profile_id: 'second', stage: 2 },
	], [{ source: 'a', target: 'c' }, { source: 'b', target: 'c' }]);
	assert.deepEqual(layout.stageLabels.map(label => label[0]), ['Stage 1', 'Stage 2']);
	assert.equal(layout.nodes[0].x, layout.nodes[1].x);
	assert.notEqual(layout.nodes[0].y, layout.nodes[1].y);
	const verticals = layout.paths.flatMap(route => {
		const lines = [];
		for (let index = 1; index < route.length; index += 2) {
			if (route[index - 1][0] === route[index][0]) {
				lines.push([route[index][0], route[index - 1][1], route[index][1]]);
			}
		}
		return lines;
	});
	assert.equal(verticals.length, 3);
	const boundaries = verticals.map(line => line[0]);
	for (const node of layout.nodes) {
		const stage = node.stage - 1;
		assert.ok(node.x - node.cardWidth / 2 > boundaries[stage]);
		assert.ok(node.x + node.cardWidth / 2 < boundaries[stage + 1]);
	}
	const [, firstTop] = layout.rectangles[0];
	const [, lastTop, , lastHeight] = layout.rectangles[1];
	for (const [, top, bottom] of verticals) {
		assert.equal(top, firstTop - 48);
		assert.equal(bottom, lastTop + lastHeight);
	}
	assert.equal(layout.rectangles.length, 3);
});
