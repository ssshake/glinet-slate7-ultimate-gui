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
		var running = String(res[0].stdout || '').trim() === '1';
		var fan = String(res[1].stdout || '').trim().split('\n');
		var cpu = fan[0] || '?';
		var duty = fan[1] || '?';
		var override = fan[2] === '1';
		var speedInput = fanInput(fan[3] || duty || '0');
		var textInput = E('input', {
			'type': 'text',
			'autocomplete': 'off',
			'style': 'width:22em;max-width:100%',
			'value': String(res[2] && res[2].stdout || '').replace(/\s+$/g, '')
		});

		var startAttrs = {
			'class': 'btn cbi-button cbi-button-apply',
			'click': ui.createHandlerFn(this, 'startPlay')
		};
		var stopAttrs = {
			'class': 'btn cbi-button cbi-button-remove',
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
				field(_('Text'), textInput),
				E('p', {}, _('Any English keyboard character. Letters are drawn as capitals.')),
				E('div', { 'class': 'cbi-page-actions' }, [
					E('button', {
						'class': 'btn cbi-button cbi-button-positive',
						'type': 'button',
						'click': ui.createHandlerFn(this, function() {
							return this.playText(textInput.value);
						})
					}, _('Play text')),
					E('button', startAttrs, _('Built-in')),
					E('button', stopAttrs, _('Stop'))
				])
			]),
			E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, _('Fan'))
			].concat(fanBody))
		]);
	},

	playText: function(text) {
		text = String(text == null ? '' : text).replace(/^\s+|\s+$/g, '');
		if (!text || !/^[\x20-\x7e]{1,80}$/.test(text)) {
			ui.addNotification(null, E('p', {}, _('Use 1 to 80 English keyboard characters.')), 'error');
			return;
		}
		return fs.exec('/bin/sh', [ '-c',
			'printf \'%s\' "$1" > /tmp/dagganet-marquee.txt; ' + STOP_BOTH +
			'sh -n /root/dagganet/lcd/text_marquee.sh || exit 1; ' +
			'start-stop-daemon -S -b -m -p /var/run/dagganet-text.pid -x /bin/sh -- /root/dagganet/lcd/text_marquee.sh || exit 1; ' +
			'sleep 1; ' +
			'kill -0 "$(cat /var/run/dagganet-text.pid)" 2>/dev/null || { echo "text marquee exited"; exit 1; }',
			'dagganet', text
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
