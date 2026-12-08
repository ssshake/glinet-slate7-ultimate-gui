'use strict';
'require view';
'require fs';
'require ui';

var PLAY = '/root/dagganet/lcd/play.sh';
var STOP_BOTH =
	'start-stop-daemon -K -p /var/run/dagganet-play.pid 2>/dev/null || true; ' +
	'start-stop-daemon -K -p /var/run/dagganet-text.pid 2>/dev/null || true; ' +
	'pids=$(pgrep -f "/root/dagganet/lcd/play[.]sh" || true); ' +
	'pids2=$(pgrep -f "/root/dagganet/lcd/text_marquee[.]sh" || true); ' +
	'killpids=""; ' +
	'for p in $pids $pids2; do [ "$p" = "$$" ] || killpids="$killpids $p"; done; ' +
	'[ -n "$killpids" ] && kill $killpids 2>/dev/null || true; ' +
	'rm -f /var/run/dagganet-play.pid /var/run/dagganet-text.pid; ' +
	'sleep 1; ';

var COLORS = [
	{ id: 'CYN', label: 'Cyan', css: '#00ffff' },
	{ id: 'MAG', label: 'Magenta', css: '#ff00ff' },
	{ id: 'GRN', label: 'Green', css: '#00ff00' },
	{ id: 'YEL', label: 'Yellow', css: '#ffff00' }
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
				'if [ -f /var/run/dagganet-fanhold.pid ] && kill -0 "$(cat /var/run/dagganet-fanhold.pid)" 2>/dev/null; then echo 1; else echo 0; fi; ' +
				'cat /etc/dagganet-fan-pwm 2>/dev/null || true'
			]).catch(function() { return { code: 1, stdout: '' }; }),
			fs.exec('/bin/sh', [ '-c', 'cat /tmp/dagganet-marquee.txt 2>/dev/null || true' ]).catch(function() { return { stdout: '' }; })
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
		var list = E('div', {});
		var preview = E('div', {
			'style': 'background:#111;color:#eee;padding:.55em .7em;min-height:2.4em;border-radius:4px;white-space:pre-wrap;line-height:1.4'
		});

		self.segments = segments;

		function syncSegments() {
			var i, seg;
			for (i = 0; i < segments.length; i++) {
				seg = segments[i];
				if (seg.input)
					seg.text = seg.input.value;
				if (seg.select)
					seg.color = seg.select.value;
			}
		}

		function paintPreview() {
			var i, seg, text, color, any;
			while (preview.firstChild)
				preview.removeChild(preview.firstChild);
			any = false;
			for (i = 0; i < segments.length; i++) {
				seg = segments[i];
				text = String(seg.input ? seg.input.value : (seg.text || ''));
				color = String(seg.select ? seg.select.value : (seg.color || 'CYN'));
				if (!text)
					continue;
				any = true;
				preview.appendChild(E('span', {
					'style': 'color:' + cssFor(color) + ';font-family:monospace;font-size:1.35em;font-weight:700;white-space:pre-wrap'
				}, text.toUpperCase()));
			}
			if (!any)
				preview.appendChild(E('span', { 'style': 'opacity:.55' }, _('Nothing to show yet.')));
		}

		function drawRows() {
			while (list.firstChild)
				list.removeChild(list.firstChild);
			if (!segments.length)
				list.appendChild(E('p', {}, _('No segments yet.')));
			segments.forEach(function(seg) {
				var input = E('input', {
					'type': 'text',
					'autocomplete': 'off',
					'style': 'width:16em;max-width:100%',
					'value': seg.text || '',
					'input': function() { paintPreview(); }
				});
				var select = E('select', {
					'change': function() { paintPreview(); }
				}, colorOptions(seg.color));
				select.value = seg.color || 'CYN';
				seg.input = input;
				seg.select = select;
				list.appendChild(E('div', {
					'style': 'display:flex;flex-wrap:wrap;align-items:center;gap:.4em;margin:.35em 0'
				}, [
					input,
					select,
					E('button', {
						'class': 'btn cbi-button',
						'type': 'button',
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
				]));
			});
			paintPreview();
		}

		function addSegment(ev) {
			if (ev && ev.preventDefault)
				ev.preventDefault();
			syncSegments();
			if (segments.length >= 12) {
				ui.addNotification(null, E('p', {}, _('Twelve segments is the maximum.')), 'error');
				return;
			}
			segments.push({
				color: COLORS[segments.length % COLORS.length].id,
				text: ''
			});
			drawRows();
		}

		drawRows();

		var startAttrs = {
			'class': 'btn cbi-button cbi-button-apply',
			'type': 'button',
			'click': ui.createHandlerFn(this, 'startPlay')
		};
		var stopAttrs = {
			'class': 'btn cbi-button cbi-button-remove',
			'type': 'button',
			'click': ui.createHandlerFn(this, 'stopPlay')
		};
		if (running)
			startAttrs.disabled = 'disabled';
		else
			stopAttrs.disabled = 'disabled';

		var fanBody = [
			E('p', {}, override
				? _('Override is holding the fan at the duty below. gl_fan is stopped.')
				: _('Stock gl_fan is in control.')),
			E('p', {}, _('CPU %s°C. Fan duty %s / 255.').format(cpu, duty)),
			field(_('Speed'), speedInput),
			E('p', {}, _('0 is off, 255 is full. The same write as custom_fan.sh, repeated every 10 seconds.')),
			E('div', { 'class': 'cbi-page-actions' }, [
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

		return E('div', { 'class': 'cbi-map' }, [
			E('h2', {}, _('Dagganet')),
			E('div', { 'class': 'cbi-map-descr' }, _('Marquee is %s.').format(PLAY)),
			E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, _('Marquee')),
				E('p', {}, running ? _('A marquee is running.') : _('No marquee is running.')),
				E('p', {}, _('Each segment keeps one color. The preview is the segments joined together.')),
				list,
				E('div', { 'class': 'cbi-page-actions' }, [
					E('button', {
						'class': 'btn cbi-button',
						'type': 'button',
						'click': addSegment
					}, _('Add segment'))
				]),
				E('p', {}, _('Preview')),
				preview,
				E('p', {}, _('Letters are drawn as capitals. A space in a segment is a gap. 80 characters in total.')),
				E('div', { 'class': 'cbi-page-actions' }, [
					E('button', {
						'class': 'btn cbi-button cbi-button-positive',
						'type': 'button',
						'click': ui.createHandlerFn(this, 'playSegments')
					}, _('Play')),
					E('button', startAttrs, _('Built-in')),
					E('button', stopAttrs, _('Stop'))
				])
			]),
			E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, _('Fan'))
			].concat(fanBody))
		]);
	},

	playSegments: function() {
		var segments = this.segments || [];
		var parts = [];
		var total = 0;
		var i, seg, text, color;

		for (i = 0; i < segments.length; i++) {
			seg = segments[i];
			text = String(seg.input ? seg.input.value : (seg.text || ''));
			color = String(seg.select ? seg.select.value : (seg.color || ''));
			if (!text)
				continue;
			if (!/^(CYN|MAG|GRN|YEL)$/.test(color) || !/^[\x20-\x7e]+$/.test(text)) {
				ui.addNotification(null, E('p', {}, _('Use English keyboard characters in each segment.')), 'error');
				return;
			}
			total += text.length;
			parts.push(color + ':' + text);
		}

		if (!parts.length || total > 80) {
			ui.addNotification(null, E('p', {}, _('Use 1 to 80 characters across the segments.')), 'error');
			return;
		}

		return fs.exec('/bin/sh', [ '-c',
			'printf \'%s\' "$1" > /tmp/dagganet-marquee.txt; ' + STOP_BOTH +
			'sh -n /root/dagganet/lcd/text_marquee.sh || exit 1; ' +
			'start-stop-daemon -S -b -m -p /var/run/dagganet-text.pid -x /bin/sh -- /root/dagganet/lcd/text_marquee.sh || exit 1; ' +
			'sleep 1; ' +
			'kill -0 "$(cat /var/run/dagganet-text.pid)" 2>/dev/null || { echo "text marquee exited"; exit 1; }',
			'dagganet', parts.join('\n')
		]).then(done);
	},

	startPlay: function() {
		return fs.exec('/bin/sh', [ '-c',
			STOP_BOTH +
			'pid=/var/run/dagganet-play.pid; ' +
			'start-stop-daemon -S -b -m -p "$pid" -x ' + PLAY + '; ' +
			'sleep 1'
		]).then(done);
	},

	stopPlay: function() {
		return fs.exec('/bin/sh', [ '-c', STOP_BOTH ]).then(done);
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

	handleSaveApply: null,
	handleSave: null,
	handleReset: null
});

function parseSegments(raw) {
	var text = String(raw || '').replace(/\s+$/g, '');
	var lines, tagged, any, i, m;

	if (!text)
		return defaultSegments();

	lines = text.split('\n');
	tagged = [];
	any = false;
	for (i = 0; i < lines.length; i++) {
		m = /^(CYN|MAG|GRN|YEL):(.*)$/.exec(lines[i]);
		if (!m)
			continue;
		any = true;
		if (tagged.length < 12)
			tagged.push({ color: m[1], text: m[2] });
	}
	if (any)
		return tagged.length ? tagged : defaultSegments();

	return [{ color: 'CYN', text: text.replace(/[^\x20-\x7e]/g, '').slice(0, 80) }];
}

function defaultSegments() {
	return [
		{ color: 'CYN', text: 'THE' },
		{ color: 'MAG', text: 'OLD' },
		{ color: 'GRN', text: 'NET' },
		{ color: 'YEL', text: '.COM' }
	];
}

function colorOptions(selected) {
	return COLORS.map(function(c) {
		var attrs = { 'value': c.id };
		if (c.id === selected)
			attrs.selected = 'selected';
		return E('option', attrs, _(c.label));
	});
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
