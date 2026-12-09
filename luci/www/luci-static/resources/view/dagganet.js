'use strict';
'require view';
'require fs';
'require ui';

var MAX_CHARS = 1000;
var SYMBOLS = '☺☻▀▄█▌▐░▒▓■□▪▫▬▲►▼◄♫♪↑●♦';
var symbolNote = null;
var SECTION = 'border:1px solid rgba(128,128,128,.45);border-radius:8px;padding:.2em 1em .9em;margin:0 0 1.15em;background:rgba(128,128,128,.08)';
var DEMOS = [
	{ id: 'starfield', label: 'Starfield' },
	{ id: 'matrix', label: 'Matrix' },
	{ id: 'plasma', label: 'Plasma' },
	{ id: 'life', label: 'Life' },
	{ id: 'fish', label: 'Fish' },
	{ id: 'mystify', label: 'Mystify' },
	{ id: 'party', label: 'Party' },
	{ id: 'comet', label: 'Comet' },
	{ id: 'castaway', label: 'Castaway' }
];
var SHOWS = [
	{ id: 'text', label: 'Text marquee' }
].concat(DEMOS);
var STOP_DEMOS = (function() {
	var s = '';
	var i, id;
	for (i = 0; i < DEMOS.length; i++) {
		id = DEMOS[i].id;
		s += 'pids=$(pgrep -f "/root/dagganet/lcd/demos/' + id + '[.]py" || true); ' +
			'for p in $pids; do [ "$p" = "$$" ] || kill $p 2>/dev/null || true; done; ';
	}
	return s + 'rm -f /var/run/dagganet-demo.pid; ';
})();
var STOP_BOTH =
	'start-stop-daemon -K -p /var/run/dagganet-play.pid >/dev/null 2>&1 || true; ' +
	'start-stop-daemon -K -p /var/run/dagganet-text.pid >/dev/null 2>&1 || true; ' +
	'pids=$(pgrep -f "/root/dagganet/lcd/play[.]sh" || true); ' +
	'pids2=$(pgrep -f "/root/dagganet/lcd/text_marquee[.]sh" || true); ' +
	'killpids=""; ' +
	'for p in $pids $pids2; do [ "$p" = "$$" ] || killpids="$killpids $p"; done; ' +
	'[ -n "$killpids" ] && kill $killpids 2>/dev/null || true; ' +
	'rm -f /var/run/dagganet-play.pid /var/run/dagganet-text.pid; ' +
	STOP_DEMOS +
	'sleep 1; ';

var COLORS = [
	{ id: 'black', label: 'Black', css: '#000000' },
	{ id: 'silver', label: 'Silver', css: '#c0c0c0' },
	{ id: 'gray', label: 'Gray', css: '#808080' },
	{ id: 'white', label: 'White', css: '#ffffff' },
	{ id: 'maroon', label: 'Maroon', css: '#800000' },
	{ id: 'red', label: 'Red', css: '#ff0000' },
	{ id: 'purple', label: 'Purple', css: '#800080' },
	{ id: 'fuchsia', label: 'Fuchsia', css: '#ff00ff' },
	{ id: 'green', label: 'Green', css: '#008000' },
	{ id: 'lime', label: 'Lime', css: '#00ff00' },
	{ id: 'olive', label: 'Olive', css: '#808000' },
	{ id: 'yellow', label: 'Yellow', css: '#ffff00' },
	{ id: 'navy', label: 'Navy', css: '#000080' },
	{ id: 'blue', label: 'Blue', css: '#0000ff' },
	{ id: 'teal', label: 'Teal', css: '#008080' },
	{ id: 'aqua', label: 'Aqua', css: '#00ffff' }
];

return view.extend({
	load: function() {
		return Promise.all([
			fs.exec('/bin/sh', [ '-c',
				"pgrep -f '/root/dagganet/lcd/play[.]sh' >/dev/null && echo 1 && exit 0; " +
				"pgrep -f '/root/dagganet/lcd/text_marquee[.]sh' >/dev/null && echo 1 || echo 0"
			]).catch(function() { return { code: 1, stdout: '0' }; }),
			fs.exec('/bin/sh', [ '-c',
				'raw=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo 0); echo $((raw / 1000)); ' +
				'cat /sys/class/thermal/cooling_device0/cur_state 2>/dev/null || echo 0; ' +
				'if [ -x /etc/init.d/dagganet-fan ]; then ' +
				'if [ -f /etc/dagganet-fan.mode ] && grep -qx override /etc/dagganet-fan.mode; then echo 1; else echo 0; fi; ' +
				'elif [ -f /var/run/dagganet-fanhold.pid ] && kill -0 "$(cat /var/run/dagganet-fanhold.pid)" 2>/dev/null; then echo 1; else echo 0; fi; ' +
				'cat /etc/dagganet-fan-pwm 2>/dev/null || true'
			]).catch(function() { return { code: 1, stdout: '' }; }),
			fs.exec('/bin/sh', [ '-c', 'if [ -s /etc/dagganet-marquee.txt ]; then cat /etc/dagganet-marquee.txt; else cat /tmp/dagganet-marquee.txt 2>/dev/null; fi' ]).catch(function() { return { stdout: '' }; }),
			fs.exec('/bin/sh', [ '-c',
				'if [ -f /var/run/dagganet-idle.pid ] && kill -0 "$(cat /var/run/dagganet-idle.pid)" 2>/dev/null; then echo 1; ' +
				'elif pgrep -f "/root/dagganet/lcd/idle_daemon[.]sh" >/dev/null; then echo 1; else echo 0; fi; ' +
				'if [ -f /etc/dagganet-idle.conf ]; then cat /etc/dagganet-idle.conf; fi; ' +
				'echo __DEMO__; ' +
				'found=none; ' +
				'for id in starfield matrix plasma life fish mystify party comet castaway; do ' +
				'if pgrep -f "/root/dagganet/lcd/demos/${id}[.]py" >/dev/null; then found=$id; break; fi; ' +
				'done; echo "$found"'
			]).catch(function() { return { stdout: '0\n__DEMO__\nnone' }; }),
			fs.exec('/bin/sh', [ '-c',
				'ls -1 /root/dagganet/custom-scripts 2>/dev/null || true; echo __BUTTONS__; ' +
				'cat /etc/dagganet-buttons.conf 2>/dev/null || true'
			]).catch(function() { return { stdout: '__BUTTONS__' }; })
		]);
	},

	render: function(res) {
		var self = this;
		var running = String(res[0].stdout || '').trim() === '1';
		var fan = String(res[1].stdout || '').trim().split('\n');
		var cpu = fan[0] || '?';
		var duty = fan[1] || '?';
		var override = fan[2] === '1';
		var speedInput = fanInput(fan[3] || duty || '0');
		var segments = parseSegments(res[2] && res[2].stdout);
		var idle = parseIdle(res[3] && res[3].stdout);
		var list = E('div', {});
		var previewTrack = E('div', {
			'style': 'overflow-x:auto;overflow-y:hidden;white-space:nowrap;flex:1 1 auto;min-width:0;line-height:1.45'
		});
		var preview = E('div', {
			'style': 'background:#111;color:#eee;padding:.9em 1em;min-height:7em;border-radius:6px;margin:0 0 1em;display:flex;align-items:center;overflow:hidden;min-width:0'
		}, [ previewTrack ]);

		self.segments = segments;

		function syncSegments() {
			var i, seg;
			for (i = 0; i < segments.length; i++) {
				seg = segments[i];
				if (seg.input)
					seg.text = seg.input.value;
				if (seg.select)
					seg.color = seg.select.value;
				if (seg.blinkBox)
					seg.blink = !!seg.blinkBox.checked;
			}
		}

		function paintPreview() {
			var i, seg, text, color, blinkOn, style, any;
			while (previewTrack.firstChild)
				previewTrack.removeChild(previewTrack.firstChild);
			any = false;
			for (i = 0; i < segments.length; i++) {
				seg = segments[i];
				text = cleanText(seg.input ? seg.input.value : (seg.text || ''));
				color = String(seg.select ? seg.select.value : (seg.color || 'aqua'));
				blinkOn = seg.blinkBox ? seg.blinkBox.checked : !!seg.blink;
				if (!text)
					continue;
				any = true;
				style = 'color:' + cssFor(color) + ';font-family:monospace;font-size:1.8em;font-weight:700;white-space:nowrap';
				if (blinkOn)
					style += ';animation:dagganet-blink .84s linear infinite';
				previewTrack.appendChild(E('span', { 'style': style }, text.toUpperCase()));
			}
			if (!any)
				previewTrack.appendChild(E('span', { 'style': 'opacity:.55' }, _('Nothing to show yet.')));
		}

		function drawRows() {
			var dragFrom = -1;
			while (list.firstChild)
				list.removeChild(list.firstChild);
			if (!segments.length)
				list.appendChild(E('p', {}, _('No segments yet.')));
			segments.forEach(function(seg) {
				var input = E('input', {
					'type': 'text',
					'autocomplete': 'off',
					'style': 'flex:1 1 16em;min-width:5em;max-width:20em;width:auto',
					'value': seg.text || '',
					'input': function() { paintPreview(); }
				});
				var select = E('select', {
					'style': 'width:auto;min-width:0;flex:0 0 auto',
					'change': function() { paintPreview(); }
				}, colorOptions(seg.color));
				select.value = seg.color || 'aqua';
				var blinkBox = E('input', {
					'type': 'checkbox',
					'style': 'width:1.1em;height:1.1em;margin:0;flex:0 0 auto',
					'change': function() { paintPreview(); }
				});
				blinkBox.checked = !!seg.blink;
				seg.input = input;
				seg.select = select;
				seg.blinkBox = blinkBox;
				var row = E('div', {
					'style': 'display:flex;flex-wrap:nowrap;align-items:center;gap:.4em;margin:.35em 0',
					'dragover': function(ev) {
						if (ev.preventDefault)
							ev.preventDefault();
						if (ev.dataTransfer)
							ev.dataTransfer.dropEffect = 'move';
					},
					'drop': function(ev) {
						var from, to, moved, raw;
						if (ev.preventDefault)
							ev.preventDefault();
						from = dragFrom;
						if (from < 0 && ev.dataTransfer) {
							raw = ev.dataTransfer.getData('text/plain');
							if (raw !== '')
								from = Number(raw);
						}
						to = segments.indexOf(seg);
						if (from < 0 || to < 0 || from === to || isNaN(from))
							return;
						syncSegments();
						moved = segments.splice(from, 1)[0];
						segments.splice(to, 0, moved);
						drawRows();
					}
				}, [
					E('span', {
						'draggable': 'true',
						'title': _('Drag to reorder'),
						'style': 'cursor:grab;user-select:none;padding:.15em .3em;opacity:.7;font-size:1.15em;line-height:1;flex:0 0 auto',
						'dragstart': function(ev) {
							dragFrom = segments.indexOf(seg);
							if (ev.dataTransfer) {
								ev.dataTransfer.effectAllowed = 'move';
								try { ev.dataTransfer.setData('text/plain', String(dragFrom)); } catch (e) {}
							}
							row.style.opacity = '.45';
						},
						'dragend': function() {
							row.style.opacity = '';
							dragFrom = -1;
						}
					}, '\u2630'),
					input,
					select,
					E('label', { 'style': 'display:inline-flex;align-items:center;gap:.3em;margin:0;width:auto;white-space:nowrap;flex:0 0 auto' }, [
						blinkBox,
						_('Blink')
					]),
					E('button', {
						'class': 'btn cbi-button',
						'type': 'button',
						'style': 'flex:0 0 auto;white-space:nowrap',
						'click': function(ev) {
							if (ev && ev.preventDefault)
								ev.preventDefault();
							syncSegments();
							var at = segments.indexOf(seg);
							if (at >= 0)
								segments.splice(at, 1);
							drawRows();
						}
					}, _('Remove'))
				]);
				list.appendChild(row);
			});
			paintPreview();
		}

		function addSegment(ev) {
			if (ev && ev.preventDefault)
				ev.preventDefault();
			syncSegments();
			segments.push({
				color: COLORS[segments.length % COLORS.length].id,
				text: '',
				blink: false
			});
			drawRows();
		}

		drawRows();

		var stopAttrs = {
			'class': 'btn cbi-button cbi-button-remove',
			'type': 'button',
			'click': ui.createHandlerFn(this, 'stopPlay')
		};
		if (!running)
			stopAttrs.disabled = 'disabled';

		var demoRows = DEMOS.map(function(demo) {
			var on = idle.demo === demo.id;
			var loadAttrs = {
				'class': 'btn cbi-button cbi-button-apply',
				'type': 'button',
				'click': ui.createHandlerFn(self, function() {
					return this.loadDemo(demo.id);
				})
			};
			var haltAttrs = {
				'class': 'btn cbi-button cbi-button-remove',
				'type': 'button',
				'click': ui.createHandlerFn(self, function() {
					return this.stopDemo(demo.id);
				})
			};
			if (on)
				loadAttrs.disabled = 'disabled';
			else
				haltAttrs.disabled = 'disabled';
			return E('div', {
				'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.5em;margin:.35em 0'
			}, [
				E('span', { 'style': 'min-width:7em' }, _(demo.label)),
				E('button', loadAttrs, _('Load')),
				E('button', haltAttrs, _('Stop'))
			]);
		});

		var idleEnable = E('input', {
			'type': 'checkbox',
			'style': 'width:1.1em;height:1.1em'
		});
		idleEnable.checked = idle.conf.enabled === '1';
		var idleMinutes = fanInput(idle.conf.minutes || '1');
		var cycleMode = idle.conf.mode === 'cycle';
		var singleShow = idle.conf.show || 'text';
		var picked = {};
		if (cycleMode) {
			String(idle.conf.cycle || 'text,starfield,matrix,plasma,life,fish,mystify,party,comet,castaway').split(',').forEach(function(id) {
				picked[id] = true;
			});
		} else {
			picked[singleShow] = true;
		}
		var cycleBoxes = SHOWS.map(function(item) {
			var box = E('input', {
				'type': 'checkbox',
				'style': 'width:1.1em;height:1.1em'
			});
			box.checked = !!picked[item.id];
			return { id: item.id, box: box };
		});
		var cycleRow = E('div', {
			'style': 'display:flex;flex-wrap:wrap;margin:.55em 0 .2em'
		}, cycleBoxes.map(function(item) {
			var label = '';
			var i;
			for (i = 0; i < SHOWS.length; i++) {
				if (SHOWS[i].id === item.id)
					label = SHOWS[i].label;
			}
			return E('label', {
				'style': 'display:inline-flex;align-items:center;gap:.3em;margin:.25em 1.1em .25em 0'
			}, [
				item.box,
				_(label)
			]);
		}));

		var fanBody = [
			E('p', {}, override
				? _('Override is holding the fan at the duty below. gl_fan is stopped.')
				: _('Stock gl_fan is in control.')),
			E('p', {}, _('CPU %s°C. Fan duty %s / 255.').format(cpu, duty)),
			field(_('Speed'), speedInput),
			E('p', {}, _('0 is off, 255 is full. A set speed is kept and applied again after a reboot. Stock returns the fan to gl_fan.')),
			E('div', { 'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.55em;margin:.7em 0 0' }, [
				E('button', {
					'class': 'btn cbi-button cbi-button-positive',
					'type': 'button',
					'click': ui.createHandlerFn(this, function() {
						return this.setFanSpeed(speedInput.value);
					})
				}, _('Set speed')),
				E('button', {
					'class': 'btn cbi-button cbi-button-reset',
					'type': 'button',
					'click': ui.createHandlerFn(this, 'stockFan')
				}, _('Stock gl_fan'))
			])
		];

		var buttonPack = parseButtonPack(res[4] && res[4].stdout);
		var savedButton = buttonPack.slots[0];
		var b;
		for (b = 0; b < 4; b++) {
			if (buttonPack.slots[b] && buttonPack.slots[b].enabled === '1') {
				savedButton = buttonPack.slots[b];
				break;
			}
		}
		var buttonRows = [ buttonFields(savedButton, buttonPack.scripts) ];

		return E('div', { 'class': 'cbi-map' }, [
			E('h2', { 'style': 'margin:0 0 1.25em' }, _('DaGGaNet')),
			E('div', { 'class': 'cbi-section', 'style': SECTION }, [
				E('h3', {}, _('Marquee')),
				E('style', {}, '@keyframes dagganet-blink{0%,49%{opacity:1}50%,100%{opacity:0}}'),
				preview,
				E('p', {}, running ? _('A marquee is running.') : _('No marquee is running.')),
				E('div', {
					'style': 'display:flex;flex-wrap:wrap;align-items:flex-start;gap:1.25em'
				}, [
					E('div', { 'style': 'flex:1 1 28em;min-width:0' }, [
						list,
						E('div', { 'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.55em;margin:.7em 0 0' }, [
							E('button', {
								'class': 'btn cbi-button',
								'type': 'button',
								'click': addSegment
							}, _('Add segment'))
						])
					]),
					E('div', { 'style': 'flex:0 0 auto;width:min-content' }, [
						symbolBar()
					])
				]),
				E('div', { 'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.55em;margin:.7em 0 0' }, [
					E('button', {
						'class': 'btn cbi-button cbi-button-positive',
						'type': 'button',
						'click': ui.createHandlerFn(this, 'playSegments')
					}, _('Play')),
					E('button', stopAttrs, _('Stop'))
				])
			]),
			E('div', { 'class': 'cbi-section', 'style': SECTION }, [
				E('h3', {}, _('Screensavers')),
				E('p', {}, idle.demo === 'none'
					? _('No screensaver is on the screen.')
					: _('%s is on the screen.').format(demoLabel(idle.demo))),
				E('div', {
					'style': 'display:grid;grid-template-columns:repeat(2, minmax(0, 1fr));gap:.15em 1.5em'
				}, demoRows),
				E('div', { 'style': 'border-top:1px solid rgba(128,128,128,.45);margin:1.15em 0 .2em;padding-top:.9em' }, [
					E('h3', {}, _('Idle screensaver')),
					E('p', {}, idle.running
						? _('The idle screensaver is enabled.')
						: _('The idle screensaver is off.')),
					E('label', { 'style': 'display:inline-flex;align-items:center;gap:.35em;margin:.35em 0' }, [
						idleEnable,
						_('Run while the screen is idle')
					]),
					E('div', { 'style': 'display:flex;align-items:center;gap:.55em;margin:.45em 0' }, [
						idleMinutes,
						E('span', {}, _('Timeout (minutes)'))
					]),
					cycleRow,
					E('div', { 'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.55em;margin:.7em 0 0' }, [
						E('button', {
							'class': 'btn cbi-button cbi-button-positive',
							'type': 'button',
							'click': ui.createHandlerFn(self, function() {
								var chosen = [];
								var i;
								for (i = 0; i < cycleBoxes.length; i++) {
									if (cycleBoxes[i].box.checked)
										chosen.push(cycleBoxes[i].id);
								}
								if (!chosen.length) {
									ui.addNotification(null, E('p', {}, _('Pick at least one screensaver.')), 'error');
									return;
								}
								return this.saveIdle(idleEnable.checked, idleMinutes.value, chosen.length > 1 ? 'cycle' : chosen[0], chosen);
							})
						}, _('Save'))
					])
				])
			]),
			E('div', { 'class': 'cbi-section', 'style': SECTION }, [
				E('h3', {}, _('Fan'))
			].concat(fanBody)),
			E('div', { 'class': 'cbi-section', 'style': SECTION }, [
				E('h3', {}, _('Script button')),
				E('p', {}, _('One button on the top left can run a script from custom-scripts. The rest of the top row shows throughput, CPU, memory, temperature, and connected clients. shutdown-pi.sh shuts down the Pi.')),
				E('p', {}, _('A one-shot runs the script with no arguments. A toggle runs it with on or off. Exit 0 keeps the label, with On or Off on a toggle, or shows OK. Exit 1 shows FAILED. Ask before running opens a yes or no prompt.')),
				E('div', {}, buttonRows.map(function(row) { return row.box; })),
				E('div', { 'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.55em;margin:.7em 0 0' }, [
					E('button', {
						'class': 'btn cbi-button cbi-button-positive',
						'type': 'button',
						'click': ui.createHandlerFn(self, function() {
							var blank = { enabled: false, label: '', script: '', mode: 'oneshot', confirm: false };
							return this.saveButtons(buttonRows.map(function(row) { return row.read(); }).concat([blank, blank, blank]));
						})
					}, _('Save'))
				])
			])
		]);
	},

	playSegments: function() {
		var segments = this.segments || [];
		var parts = [];
		var total = 0;
		var i, seg, text, color, blinkOn;

		for (i = 0; i < segments.length; i++) {
			seg = segments[i];
			text = cleanText(seg.input ? seg.input.value : (seg.text || ''));
			color = String(seg.select ? seg.select.value : (seg.color || ''));
			blinkOn = seg.blinkBox ? seg.blinkBox.checked : !!seg.blink;
			if (!text)
				continue;
			color = normalizeColor(color);
			if (!color || !textOk(text)) {
				ui.addNotification(null, E('p', {}, _('Use English keyboard characters, or a symbol from the row above.')), 'error');
				return;
			}
			total += text.length;
			parts.push((blinkOn ? color + '!' : color) + ':' + text);
		}

		if (!parts.length || total > MAX_CHARS) {
			ui.addNotification(null, E('p', {}, _('Use 1 to %s characters across the segments.').format(MAX_CHARS)), 'error');
			return;
		}

		return fs.exec('/bin/sh', [ '-c',
			'printf \'%s\' "$1" > /etc/dagganet-marquee.txt; ' +
			'printf \'%s\' "$1" > /tmp/dagganet-marquee.txt; ' + STOP_BOTH +
			'sh -n /root/dagganet/lcd/text_marquee.sh || exit 1; ' +
			'start-stop-daemon -S -b -m -p /var/run/dagganet-text.pid -x /bin/sh -- /root/dagganet/lcd/text_marquee.sh || exit 1; ' +
			'sleep 1; ' +
			'kill -0 "$(cat /var/run/dagganet-text.pid)" 2>/dev/null || { echo "text marquee exited"; cat /tmp/dagganet-marquee.err 2>/dev/null; exit 1; }',
			'dagganet', parts.join('\n')
		]).then(done);
	},

	stopPlay: function() {
		return fs.exec('/bin/sh', [ '-c', STOP_BOTH ]).then(done);
	},

	loadDemo: function(id) {
		if (!demoKnown(id))
			return;
		return fs.exec('/bin/sh', [ '-c',
			STOP_BOTH +
			'py=$(command -v python3) || { echo "python3 is not installed"; exit 1; }; ' +
			'start-stop-daemon -S -b -m -p /var/run/dagganet-demo.pid -x "$py" -- /root/dagganet/lcd/demos/' + id + '.py || exit 1; ' +
			'sleep 1; ' +
			'kill -0 "$(cat /var/run/dagganet-demo.pid)" 2>/dev/null || { echo "demo exited"; exit 1; }'
		]).then(done);
	},

	stopDemo: function(id) {
		if (!demoKnown(id))
			return;
		return fs.exec('/bin/sh', [ '-c',
			'pids=$(pgrep -f "/root/dagganet/lcd/demos/' + id + '[.]py" || true); ' +
			'for p in $pids; do [ "$p" = "$$" ] || kill $p 2>/dev/null || true; done; ' +
			'rm -f /var/run/dagganet-demo.pid; sleep 1'
		]).then(done);
	},

	saveIdle: function(enabled, minutes, show, cycle) {
		var mins = String(minutes == null ? '' : minutes).trim();
		var mode, single, list, i;
		if (!/^\d{1,4}$/.test(mins) || Number(mins) < 1 || Number(mins) > 1440) {
			ui.addNotification(null, E('p', {}, _('Enter a timeout from 1 to 1440 minutes.')), 'error');
			return;
		}
		if (show === 'cycle') {
			mode = 'cycle';
			single = 'text';
			list = [];
			for (i = 0; i < cycle.length; i++) {
				if (showKnown(cycle[i]))
					list.push(cycle[i]);
			}
			if (!list.length) {
				ui.addNotification(null, E('p', {}, _('Pick at least one item to cycle.')), 'error');
				return;
			}
		} else if (showKnown(show)) {
			mode = 'single';
			single = show;
			list = cycle;
		} else {
			ui.addNotification(null, E('p', {}, _('Choose what the idle screen should show.')), 'error');
			return;
		}
		return fs.exec('/bin/sh', [ '-c',
			'printf "%s\\n" ' +
			'"enabled=$1" "minutes=$2" "mode=$3" "show=$4" "cycle=$5" > /etc/dagganet-idle.conf || exit 1; ' +
			'if [ -x /etc/init.d/dagganet-idle ]; then ' +
			'if [ "$1" = 1 ]; then /etc/init.d/dagganet-idle enable; /etc/init.d/dagganet-idle restart || exit 1; ' +
			'else /etc/init.d/dagganet-idle stop || true; fi; ' +
			'else ' +
			'start-stop-daemon -K -p /var/run/dagganet-idle.pid >/dev/null 2>&1 || true; ' +
			'pids=$(pgrep -f "/root/dagganet/lcd/idle_daemon[.]sh" || true); ' +
			'for p in $pids; do [ "$p" = "$$" ] || kill $p 2>/dev/null || true; done; ' +
			'rm -f /var/run/dagganet-idle.pid; ' +
			'sleep 1; ' +
			'if [ "$1" = 1 ]; then ' +
			'start-stop-daemon -S -b -m -p /var/run/dagganet-idle.pid -x /bin/sh -- /root/dagganet/lcd/idle_daemon.sh || exit 1; ' +
			'sleep 1; ' +
			'kill -0 "$(cat /var/run/dagganet-idle.pid)" 2>/dev/null || { echo "idle screensaver exited"; exit 1; }; ' +
			'fi; fi',
			'dagganet',
			enabled ? '1' : '0',
			mins,
			mode,
			single,
			(list || []).join(',')
		]).then(done);
	},

	setFanSpeed: function(speed) {
		speed = String(speed == null ? '' : speed).trim();
		if (!/^\d{1,3}$/.test(speed) || Number(speed) > 255) {
			ui.addNotification(null, E('p', {}, _('Enter a fan duty from 0 to 255.')), 'error');
			return;
		}
		return fs.exec('/bin/sh', [ '/root/dagganet/fan/fan_override.sh', 'set', speed ]).then(done);
	},

	stockFan: function() {
		return fs.exec('/bin/sh', [ '/root/dagganet/fan/fan_override.sh', 'stock' ]).then(done);
	},

	saveButtons: function(rows) {
		var args = [ 'dagganet' ];
		var i, row, label, script;
		for (i = 0; i < rows.length; i++) {
			row = rows[i];
			label = String(row.label || '').replace(/^\s+|\s+$/g, '');
			script = String(row.script || '').replace(/^\s+|\s+$/g, '');
			if (row.enabled) {
				if (!/^[A-Za-z0-9 ]{1,16}$/.test(label)) {
					ui.addNotification(null, E('p', {}, _('The script button needs a label of up to 16 letters, numbers, or spaces.')), 'error');
					return;
				}
				if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(script)) {
					ui.addNotification(null, E('p', {}, _('The script button needs a script from custom-scripts.')), 'error');
					return;
				}
			}
			args.push(row.enabled ? '1' : '0', label, script, row.mode === 'toggle' ? 'toggle' : 'oneshot', row.confirm ? '1' : '0');
		}
		return fs.exec('/bin/sh', [ '-c',
			'set -f; umask 022; tmp=/tmp/dagganet-buttons.$$; : > "$tmp" || exit 1; ' +
			'write_one() { ' +
			'n=$1; en=$2; label=$3; script=$4; mode=$5; confirm=$6; ' +
			'case "$en" in 0|1) ;; *) echo "bad enable"; exit 1 ;; esac; ' +
			'case "$mode" in oneshot|toggle) ;; *) echo "bad mode"; exit 1 ;; esac; ' +
			'case "$confirm" in 0|1) ;; *) echo "bad confirm"; exit 1 ;; esac; ' +
			'if [ "$en" = 1 ]; then ' +
			'[ -n "$label" ] || { echo "Button $n needs a label"; exit 1; }; ' +
			'[ -n "$script" ] || { echo "Button $n needs a script"; exit 1; }; ' +
			'case "$script" in *[!A-Za-z0-9._-]*) echo "bad script"; exit 1 ;; esac; ' +
			'[ -f "/root/dagganet/custom-scripts/$script" ] || { echo "No script named $script"; exit 1; }; ' +
			'fi; ' +
			'printf "%s\\n" "slot=$n" "enabled=$en" "label=$label" "script=$script" "mode=$mode" "confirm=$confirm" ""; ' +
			'}; ' +
			'{ ' +
			'write_one 1 "$1" "$2" "$3" "$4" "$5"; ' +
			'write_one 2 "$6" "$7" "$8" "$9" "${10}"; ' +
			'write_one 3 "${11}" "${12}" "${13}" "${14}" "${15}"; ' +
			'write_one 4 "${16}" "${17}" "${18}" "${19}" "${20}"; ' +
			'} > "$tmp" && mv "$tmp" /etc/dagganet-buttons.conf'
		].concat(args)).then(done);
	},

	handleSaveApply: null,
	handleSave: null,
	handleReset: null
});

function parseIdle(stdout) {
	var text = String(stdout || '');
	var parts = text.split('__DEMO__');
	var head = String(parts[0] || '').split('\n');
	var conf = {};
	var i, line, eq, demo;
	for (i = 1; i < head.length; i++) {
		line = head[i];
		eq = line.indexOf('=');
		if (eq > 0)
			conf[line.slice(0, eq)] = line.slice(eq + 1).replace(/\r/g, '').trim();
	}
	if (conf.show === 'marquee')
		conf.show = 'text';
	if (conf.show === 'fire')
		conf.show = 'life';
	if (conf.show === 'tunnel')
		conf.show = 'fish';
	if (conf.cycle)
		conf.cycle = conf.cycle.split(',').map(function(id) {
			if (id === 'marquee' || !id)
				return '';
			if (id === 'fire')
				return 'life';
			if (id === 'tunnel')
				return 'fish';
			return id;
		}).filter(function(id) {
			return id;
		}).join(',');
	demo = String(parts[1] || 'none').trim().split('\n')[0] || 'none';
	if (!demoKnown(demo))
		demo = 'none';
	return {
		running: head[0].trim() === '1',
		conf: conf,
		demo: demo
	};
}

function demoKnown(id) {
	var i;
	for (i = 0; i < DEMOS.length; i++) {
		if (DEMOS[i].id === id)
			return true;
	}
	return false;
}

function showKnown(id) {
	var i;
	for (i = 0; i < SHOWS.length; i++) {
		if (SHOWS[i].id === id)
			return true;
	}
	return false;
}

function demoLabel(id) {
	var i;
	for (i = 0; i < DEMOS.length; i++) {
		if (DEMOS[i].id === id)
			return DEMOS[i].label;
	}
	return id;
}

function parseSegments(raw) {
	var text = String(raw || '').replace(/\s+$/g, '');
	var lines, tagged, any, i, m, color;

	if (!text)
		return defaultSegments();

	lines = text.split('\n');
	tagged = [];
	any = false;
	for (i = 0; i < lines.length; i++) {
		m = /^([A-Za-z]+)(!?):(.*)$/.exec(lines[i]);
		if (!m)
			continue;
		color = normalizeColor(m[1]);
		if (!color)
			continue;
		any = true;
		tagged.push({ color: color, text: m[3], blink: m[2] === '!' });
	}
	if (any)
		return tagged.length ? tagged : defaultSegments();

	return [{ color: 'aqua', text: keepAllowed(text) }];
}

function defaultSegments() {
	return [
		{ color: 'aqua', text: 'THE' },
		{ color: 'fuchsia', text: 'OLD' },
		{ color: 'lime', text: 'NET' },
		{ color: 'yellow', text: '.COM' }
	];
}

function normalizeColor(id) {
	var legacy = {
		CYN: 'aqua',
		MAG: 'fuchsia',
		GRN: 'lime',
		YEL: 'yellow',
		grey: 'gray'
	};
	var i;
	if (legacy[id])
		return legacy[id];
	for (i = 0; i < COLORS.length; i++) {
		if (COLORS[i].id === id)
			return id;
	}
	return '';
}

function colorOptions(selected) {
	return COLORS.map(function(c) {
		var attrs = { 'value': c.id };
		if (c.id === selected)
			attrs.selected = 'selected';
		return E('option', attrs, _(c.label));
	});
}

function cleanText(value) {
	return String(value == null ? '' : value).replace(/[\r\n]+/g, ' ');
}

function textOk(text) {
	var i, ch, c;
	for (i = 0; i < text.length; i++) {
		ch = text.charAt(i);
		c = text.charCodeAt(i);
		if (c >= 0x20 && c <= 0x7e)
			continue;
		if (SYMBOLS.indexOf(ch) >= 0)
			continue;
		return false;
	}
	return text.length > 0;
}

function keepAllowed(text) {
	var out = '';
	var i, ch, c;
	for (i = 0; i < text.length && out.length < MAX_CHARS; i++) {
		ch = text.charAt(i);
		c = text.charCodeAt(i);
		if ((c >= 0x20 && c <= 0x7e) || SYMBOLS.indexOf(ch) >= 0)
			out += ch;
	}
	return out;
}

function symbolBar() {
	var buttons = [];
	var i, sym;
	for (i = 0; i < SYMBOLS.length; i++) {
		sym = SYMBOLS.charAt(i);
		buttons.push(symbolButton(sym));
	}
	symbolNote = E('p', { 'style': 'min-height:1.4em;margin:.45em 0 0' }, '');
	return E('div', {}, [
		E('div', {
			'style': 'display:grid;grid-template-columns:repeat(4, 2.5em);gap:.35em'
		}, buttons),
		symbolNote
	]);
}

function symbolButton(sym) {
	return E('button', {
		'class': 'btn cbi-button',
		'type': 'button',
		'style': 'width:100%;min-width:0;height:2.2em;padding:0;font-size:1.15em',
		'click': function(ev) {
			if (ev && ev.preventDefault)
				ev.preventDefault();
			copySymbol(sym);
		}
	}, sym);
}

function copySymbol(sym) {
	var finish = function(ok) {
		if (!symbolNote)
			return;
		symbolNote.textContent = ok
			? _('Copied. Paste it into a segment.')
			: _('Could not copy that symbol.');
	};
	if (navigator.clipboard && navigator.clipboard.writeText) {
		navigator.clipboard.writeText(sym).then(function() {
			finish(true);
		}, function() {
			finish(legacyCopy(sym));
		});
		return;
	}
	finish(legacyCopy(sym));
}

function legacyCopy(sym) {
	var ta = E('textarea', {
		'style': 'position:fixed;top:0;left:0;width:2em;height:2em;opacity:0'
	});
	var ok = false;
	document.body.appendChild(ta);
	ta.value = sym;
	ta.focus();
	ta.select();
	try {
		ok = document.execCommand('copy');
	} catch (e) {
		ok = false;
	}
	document.body.removeChild(ta);
	return ok;
}

function cssFor(id) {
	var i;
	for (i = 0; i < COLORS.length; i++) {
		if (COLORS[i].id === id)
			return COLORS[i].css;
	}
	return '#00ffff';
}

function fanInput(value) {
	return E('input', {
		'type': 'text',
		'inputmode': 'numeric',
		'autocomplete': 'off',
		'style': 'width:6em',
		'value': value
	});
}

function parseButtonPack(stdout) {
	var text = String(stdout || '');
	var parts = text.split('__BUTTONS__');
	var scripts = [];
	var slots = [ {}, {}, {}, {} ];
	var seen = {};
	var cur = null;
	String(parts[0] || '').split('\n').forEach(function(name) {
		name = name.replace(/\r/g, '').trim();
		if (/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(name) && !seen[name]) {
			seen[name] = true;
			scripts.push(name);
		}
	});
	String(parts[1] || '').split('\n').forEach(function(line) {
		var eq = line.indexOf('=');
		var key, value, n;
		line = line.replace(/\r/g, '');
		if (eq < 1)
			return;
		key = line.slice(0, eq);
		value = line.slice(eq + 1).trim();
		if (key === 'slot') {
			n = Number(value) - 1;
			cur = (n >= 0 && n < 4) ? slots[n] : null;
			return;
		}
		if (cur)
			cur[key] = value;
	});
	return { scripts: scripts, slots: slots };
}

function buttonFields(saved, scripts) {
	var enable = E('input', { 'type': 'checkbox', 'style': 'width:1.1em;height:1.1em' });
	var label = E('input', { 'type': 'text', 'style': 'width:12em', 'maxlength': '16' });
	var names = scripts.slice();
	var mode = E('select', {}, [
		E('option', { 'value': 'oneshot' }, _('One-shot')),
		E('option', { 'value': 'toggle' }, _('Toggle'))
	]);
	var confirm = E('input', { 'type': 'checkbox', 'style': 'width:1.1em;height:1.1em' });
	var options;
	saved = saved || {};
	enable.checked = saved.enabled === '1';
	label.value = saved.label || '';
	if (saved.script && names.indexOf(saved.script) < 0)
		names.push(saved.script);
	options = [ E('option', { 'value': '' }, _('Choose a script')) ].concat(names.map(function(name) {
		return E('option', { 'value': name }, name);
	}));
	var select = E('select', {}, options);
	select.value = saved.script || '';
	mode.value = saved.mode === 'toggle' ? 'toggle' : 'oneshot';
	confirm.checked = saved.confirm === '1';
	return {
		box: E('div', { 'style': 'margin:.8em 0;padding:.6em 0;border-top:1px solid rgba(255,255,255,.12)' }, [
			field(_('Show'), E('label', { 'style': 'display:inline-flex;align-items:center;gap:.35em;margin:0' }, [
				enable,
				_('Show this button')
			])),
			field(_('Label'), label),
			field(_('Script'), select),
			field(_('Kind'), mode),
			field(_('Confirm'), E('label', { 'style': 'display:inline-flex;align-items:center;gap:.35em;margin:0' }, [
				confirm,
				_('Ask before running')
			]))
		]),
		read: function() {
			return {
				enabled: !!enable.checked,
				label: label.value,
				script: select.value,
				mode: mode.value,
				confirm: !!confirm.checked
			};
		}
	};
}

function field(label, input) {
	return E('div', { 'class': 'cbi-value' }, [
		E('label', { 'class': 'cbi-value-title' }, label),
		E('div', { 'class': 'cbi-value-field' }, [ input ])
	]);
}

function done(res) {
	if (res.code !== 0) {
		ui.addNotification(null, E('p', {}, (res.stderr || res.stdout || _('Command failed')).trim()), 'error');
		return;
	}
	location.reload();
}
