'use strict';
'require view';
'require fs';
'require uci';
'require ui';

var PLAY = '/root/dagganet/lcd/play.sh';

return view.extend({
	load: function() {
		return Promise.all([
			fs.exec('/bin/sh', [ '-c',
				"pgrep -f '/root/dagganet/lcd/play[.]sh' >/dev/null && echo 1 || echo 0"
			]).catch(function() { return { code: 1, stdout: '0' }; }),
			uci.load('glfan').catch(function() { return null; }),
			fs.read('/etc/dagganet-glfan.bak').catch(function() { return ''; })
		]);
	},

	render: function(res) {
		var running = String(res[0].stdout || '').trim() === '1';
		var saved = String(res[2] || '').trim();
		var g = {};

		if (res[1]) {
			var list = uci.sections('glfan', 'globals') || [];
			g = list[0] || {};
		}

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
			E('p', {}, _('Same three glfan options as stock-fan-modify.sh. The first Apply keeps the previous values so Restore can put them back.'))
		];

		if (!res[1]) {
			fanBody.push(E('p', {}, _('glfan config is not available.')));
		} else {
			fanBody.push(
				field('dagganet-temp', _('Temperature'), g.temperature),
				field('dagganet-integ', _('Integration'), g.integration),
				field('dagganet-diff', _('Differential'), g.differential)
			);
			if (saved)
				fanBody.push(E('p', {}, _('Saved: %s').format(saved.replace(/\n/g, ', '))));
			var actions = [
				E('button', {
					'class': 'btn cbi-button cbi-button-apply',
					'click': ui.createHandlerFn(this, 'applyFan')
				}, _('Apply'))
			];
			if (saved) {
				actions.push(E('button', {
					'class': 'btn cbi-button cbi-button-reset',
					'click': ui.createHandlerFn(this, 'restoreFan')
				}, _('Restore')));
			}
			fanBody.push(E('div', { 'class': 'cbi-page-actions' }, actions));
		}

		return E('div', { 'class': 'cbi-map' }, [
			E('h2', {}, _('Dagganet')),
			E('div', { 'class': 'cbi-map-descr' }, _('Marquee is %s.').format(PLAY)),
			E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, _('Marquee')),
				E('p', {}, running ? _('play.sh is running.') : _('play.sh is not running.')),
				E('div', { 'class': 'cbi-page-actions' }, [
					E('button', startAttrs, _('Start')),
					E('button', stopAttrs, _('Stop'))
				])
			]),
			E('div', { 'class': 'cbi-section' }, [
				E('h3', {}, _('Stock fan'))
			].concat(fanBody))
		]);
	},

	startPlay: function() {
		return fs.exec('/bin/sh', [ '-c',
			'pid=/var/run/dagganet-play.pid; ' +
			'[ -f "$pid" ] && kill -0 "$(cat "$pid")" 2>/dev/null && exit 0; ' +
			'start-stop-daemon -S -b -m -p "$pid" -x ' + PLAY + '; ' +
			'sleep 1'
		]).then(done);
	},

	stopPlay: function() {
		return fs.exec('/bin/sh', [ '-c',
			'start-stop-daemon -K -p /var/run/dagganet-play.pid 2>/dev/null || true; ' +
			'pids=$(pgrep -f "/root/dagganet/lcd/play[.]sh" || true); ' +
			'[ -n "$pids" ] && kill $pids 2>/dev/null || true; ' +
			'rm -f /var/run/dagganet-play.pid; ' +
			'sleep 1'
		]).then(done);
	},

	applyFan: function() {
		var temp = document.getElementById('dagganet-temp').value;
		var integ = document.getElementById('dagganet-integ').value;
		var diff = document.getElementById('dagganet-diff').value;
		if (!/^\d{1,4}$/.test(temp) || !/^\d{1,4}$/.test(integ) || !/^\d{1,4}$/.test(diff)) {
			ui.addNotification(null, E('p', {}, _('Enter whole numbers for all three fan values.')), 'error');
			return;
		}
		return fs.exec('/bin/sh', [ '-c',
			'case $1 in \'\'|*[!0-9]*) echo bad temperature; exit 2;; esac; ' +
			'case $2 in \'\'|*[!0-9]*) echo bad integration; exit 2;; esac; ' +
			'case $3 in \'\'|*[!0-9]*) echo bad differential; exit 2;; esac; ' +
			'bak=/etc/dagganet-glfan.bak; ' +
			'if [ ! -s "$bak" ]; then ' +
			'{ echo "temperature=$(uci -q get glfan.@globals[0].temperature)"; ' +
			'echo "integration=$(uci -q get glfan.@globals[0].integration)"; ' +
			'echo "differential=$(uci -q get glfan.@globals[0].differential)"; } > "$bak"; ' +
			'fi; ' +
			'uci set "glfan.@globals[0].temperature=$1"; ' +
			'uci set "glfan.@globals[0].integration=$2"; ' +
			'uci set "glfan.@globals[0].differential=$3"; ' +
			'uci commit glfan; ' +
			'/etc/init.d/gl_fan restart',
			'dagganet', temp, integ, diff
		]).then(done);
	},

	restoreFan: function() {
		return fs.exec('/bin/sh', [ '-c',
			'bak=/etc/dagganet-glfan.bak; ' +
			'[ -s "$bak" ] || { echo "No saved fan settings"; exit 1; }; ' +
			'temperature=; integration=; differential=; ' +
			'. "$bak"; ' +
			'uci set "glfan.@globals[0].temperature=$temperature"; ' +
			'uci set "glfan.@globals[0].integration=$integration"; ' +
			'uci set "glfan.@globals[0].differential=$differential"; ' +
			'uci commit glfan; ' +
			'/etc/init.d/gl_fan restart; ' +
			'rm -f "$bak"'
		]).then(done);
	},

	handleSaveApply: null,
	handleSave: null,
	handleReset: null
});

function field(id, label, value) {
	return E('div', { 'class': 'cbi-value' }, [
		E('label', { 'class': 'cbi-value-title', 'for': id }, label),
		E('div', { 'class': 'cbi-value-field' }, [
			E('input', {
				'id': id,
				'class': 'cbi-input-text',
				'type': 'number',
				'min': '0',
				'step': '1',
				'value': value != null ? String(value) : ''
			})
		])
	]);
}

function done(res) {
	if (res.code !== 0) {
		ui.addNotification(null, E('p', {}, (res.stderr || res.stdout || _('Command failed')).trim()), 'error');
		return;
	}
	location.reload();
}
