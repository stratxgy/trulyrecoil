document.addEventListener('DOMContentLoaded', function() {
    const slider = document.getElementById("recoil-slider");
    const sliderValue = document.getElementById("slider-value");
    const hSlider = document.getElementById("horizontal-slider");
    const hValue = document.getElementById("horizontal-value");
    const delaySlider = document.getElementById("delay-slider");
    const delayValue = document.getElementById("delay-value");
    const durationSlider = document.getElementById("duration-slider");
    const durationValue = document.getElementById("duration-value");
    const gunNameInput = document.getElementById("gun-name");
    const saveBtn = document.getElementById("save-btn");
    const deleteBtn = document.getElementById("delete-btn");
    const overwriteBtn = document.getElementById("overwrite-btn");
    const configsDropdown = document.getElementById("configs-dropdown");
    const configSearch = document.getElementById("config-search");
    const toggleBtn = document.getElementById("toggle-btn");
    const toggleButtonSelect = document.getElementById("toggle-button-select");
    const configFilesDropdown = document.getElementById("config-files-dropdown");
    const newConfigNameInput = document.getElementById("new-config-name");
    const createConfigBtn = document.getElementById("create-config-btn");
    const deleteConfigBtn = document.getElementById("delete-config-btn");
    const currentConfigBadge = document.getElementById("current-config-badge");
    const rfToggle = document.getElementById("rf-toggle");
    const rfDelaySlider = document.getElementById("rf-delay-slider");
    const rfDelayValue = document.getElementById("rf-delay-value");
    const rfRandomToggle = document.getElementById("rf-random-toggle");
    const rfRandomMinSlider = document.getElementById("rf-random-min-slider");
    const rfRandomMinValue = document.getElementById("rf-random-min-value");
    const rfRandomMaxSlider = document.getElementById("rf-random-max-slider");
    const rfRandomMaxValue = document.getElementById("rf-random-max-value");
    const rfToggleButtonSelect = document.getElementById("rf-toggle-button-select");
    const requireRmb = document.getElementById("require-rmb");
    const deviceStatus = document.getElementById("device-status");
    const appVersion = document.getElementById("app-version");

    // Sensitivity conversion elements
    const sensEls = {
        enabled: document.getElementById("sens-enabled"),
        result: document.getElementById("sens-result"),
        preview: document.getElementById("sens-preview"),
        dpi: document.getElementById("sens-dpi"),
        fov: document.getElementById("sens-fov"),
        hipH: document.getElementById("sens-hip-h"),
        hipV: document.getElementById("sens-hip-v"),
        dpiHelp: document.getElementById("sens-dpi-help"),
        dpiHint: document.getElementById("sens-dpi-hint"),
        adsMode: document.getElementById("sens-ads-mode"),
        adsStandard: document.getElementById("sens-ads-standard"),
        adsStandardWrap: document.getElementById("sens-ads-standard-wrap"),
        adsAdvancedWrap: document.getElementById("sens-ads-advanced-wrap"),
        optic: document.getElementById("sens-optic"),
        opticHint: document.getElementById("sens-optic-hint"),
        baseDpi: document.getElementById("sens-base-dpi"),
        baseFov: document.getElementById("sens-base-fov"),
        baseHipH: document.getElementById("sens-base-hip-h"),
        baseHipV: document.getElementById("sens-base-hip-v"),
        baseAspect: document.getElementById("sens-base-aspect"),
        baseUnit: document.getElementById("sens-base-unit"),
        baseXf: document.getElementById("sens-base-xf"),
        userAspect: document.getElementById("sens-user-aspect"),
        trim: document.getElementById("sens-trim"),
        userUnit: document.getElementById("sens-user-unit"),
        userXf: document.getElementById("sens-user-xf"),
        otherAds: document.getElementById("sens-other-ads"),
        gunZooms: document.getElementById("sens-gun-zooms"),
    };

    // Humanization elements
    const humEls = {
        toggle: document.getElementById("hum-toggle"),
        modeSimple: document.getElementById("hum-mode-simple"),
        modeAdvanced: document.getElementById("hum-mode-advanced"),
        modeHint: document.getElementById("hum-mode-hint"),
        simplePanel: document.getElementById("hum-simple-panel"),
        advancedPanel: document.getElementById("hum-advanced-panel"),
        movementSlider: document.getElementById("hum-movement-slider"),
        movementValue: document.getElementById("hum-movement-value"),
        verticalSlider: document.getElementById("hum-vertical-slider"),
        verticalValue: document.getElementById("hum-vertical-value"),
        horizontalSlider: document.getElementById("hum-horizontal-slider"),
        horizontalValue: document.getElementById("hum-horizontal-value"),
        intervalSlider: document.getElementById("hum-interval-slider"),
        intervalValue: document.getElementById("hum-interval-value"),
        timingSlider: document.getElementById("hum-timing-slider"),
        timingValue: document.getElementById("hum-timing-value"),
        seed: document.getElementById("hum-seed"),
        newSeed: document.getElementById("hum-new-seed"),
        reset: document.getElementById("hum-reset"),
        status: document.getElementById("hum-status"),
        message: document.getElementById("hum-message"),
    };

    // Authentication: a token passed in the URL fragment (#token=...) or legacy
    // query (?token=...) is exchanged once for an HttpOnly cookie via POST /auth.
    // All later REST and WebSocket calls authenticate with the cookie, so the
    // token never appears in request URLs or access logs.
    function apiUrl(path) {
        return path;
    }

    async function bootstrapAuth() {
        let token = new URLSearchParams(location.hash.slice(1)).get('token');
        if (!token) token = new URLSearchParams(location.search).get('token');
        if (!token) return true;
        try {
            const res = await fetch('/auth', {
                method: 'POST',
                headers: { 'Authorization': 'Bearer ' + token }
            });
            if (!res.ok) return false;
            // Remove the token from the address bar/history after exchanging it.
            history.replaceState(null, '', location.pathname);
            return true;
        } catch (e) {
            return false;
        }
    }

    window.addEventListener('hashchange', function() {
        if (new URLSearchParams(location.hash.slice(1)).get('token')) {
            bootstrapAuth().then(ok => { if (ok) location.reload(); });
        }
    });
    function messageFrom(data, fallback) {
        if (!data) return fallback;
        if (data.message) return data.message;
        if (typeof data.detail === 'string') return data.detail;
        if (Array.isArray(data.detail)) return data.detail.map(d => d.msg || JSON.stringify(d)).join('\n');
        return fallback;
    }

    let ws;
    function connectWs() {
        const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
        ws = new WebSocket(proto + '//' + location.host + '/ws');
        ws.onopen = () => sendAll();
        ws.onclose = () => setTimeout(connectWs, 2000);
    }

    function noteLocalChange() {
        localChangeVersion++;
        lastLocalChangeAt = Date.now();
    }

    function sendAll() {
        noteLocalChange();
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
                pull_down: parseFloat(sliderValue.value) || 0,
                horizontal: parseFloat(hValue.value) || 0,
                horizontal_delay_ms: parseInt(delayValue.value) || 0,
                horizontal_duration_ms: parseInt(durationValue.value) || 0,
                rapid_fire_enabled: rfToggle.classList.contains('enabled'),
                rapid_fire_delay_ms: parseInt(rfDelayValue.value) || 100,
                rapid_fire_random_enabled: rfRandomToggle.checked,
                rapid_fire_random_min: parseInt(rfRandomMinValue.value) || 50,
                rapid_fire_random_max: parseInt(rfRandomMaxValue.value) || 150,
                rapid_fire_toggle_button: rfToggleButtonSelect.value,
                require_rmb: requireRmb.checked,
                current_gun: currentGun
            }));
        }
    }

    let localChangeVersion = 0;
    let lastLocalChangeAt = 0;

    function syncPair(sliderEl, inputEl) {
        sliderEl.oninput = () => { inputEl.value = sliderEl.value; sendAll(); };
        inputEl.oninput = () => { sliderEl.value = inputEl.value; sendAll(); };
    }
    syncPair(slider, sliderValue);
    syncPair(hSlider, hValue);
    syncPair(delaySlider, delayValue);
    syncPair(durationSlider, durationValue);
    syncPair(rfDelaySlider, rfDelayValue);
    syncPair(rfRandomMinSlider, rfRandomMinValue);
    syncPair(rfRandomMaxSlider, rfRandomMaxValue);
    toggleBtn.onclick = toggleStatus;
    rfToggle.onclick = function() {
        rfToggle.classList.toggle('enabled');
        rfToggle.classList.toggle('disabled');
        rfToggle.textContent = rfToggle.classList.contains('enabled') ? 'ON' : 'OFF';
        sendAll();
    };
    rfRandomToggle.onchange = sendAll;
    rfToggleButtonSelect.onchange = sendAll;
    requireRmb.onchange = sendAll;
    saveBtn.onclick = saveConfig;
    deleteBtn.onclick = deleteConfig;
    overwriteBtn.onclick = overwriteConfig;
    configsDropdown.onchange = activateConfig;
    toggleButtonSelect.onchange = changeToggleButton;

    document.querySelectorAll('.tab').forEach(tab => {
        tab.onclick = () => {
            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById('tab-' + tab.dataset.tab).classList.add('active');
        };
    });

    function updateToggleButton(isEnabled) {
        toggleBtn.textContent = isEnabled ? 'ON' : 'OFF';
        toggleBtn.className = isEnabled ? 'enabled' : 'disabled';
    }

    function updateDeviceStatus(connected) {
        if (connected === undefined) return;
        deviceStatus.classList.remove('connected', 'disconnected', 'unknown');
        deviceStatus.classList.add(connected ? 'connected' : 'disconnected');
        deviceStatus.textContent = connected ? 'MAKCU: connected' : 'MAKCU: disconnected';
    }

    function getStatus() {
        const requestVersion = localChangeVersion;
        return fetch(apiUrl('/status')).then(r => {
            if (r.status === 401) {
                toggleBtn.textContent = 'TOKEN REQUIRED';
                toggleBtn.className = 'disabled';
                return null;
            }
            return r.json();
        }).then(data => {
            if (!data) return;
            // Ignore responses that were in flight while a local edit was made, so
            // stale poll results cannot overwrite controls the user just changed.
            const canSync = requestVersion === localChangeVersion &&
                (Date.now() - lastLocalChangeAt > 400);
            if (canSync) updateToggleButton(data.is_enabled);
            updateDeviceStatus(data.makcu_connected);
            if (appVersion && data.version) appVersion.textContent = 'v' + data.version;
            if (canSync && data.toggle_button !== undefined) toggleButtonSelect.value = data.toggle_button;
            if (data.current_config_file) currentConfigBadge.textContent = data.current_config_file.replace('.json', '');
            if (canSync && data.rapid_fire_enabled !== undefined) {
                rfToggle.classList.remove('enabled', 'disabled');
                rfToggle.classList.add(data.rapid_fire_enabled ? 'enabled' : 'disabled');
                rfToggle.textContent = data.rapid_fire_enabled ? 'ON' : 'OFF';
                rfDelayValue.value = data.rapid_fire_delay_ms;
                rfDelaySlider.value = data.rapid_fire_delay_ms;
                rfRandomToggle.checked = data.rapid_fire_random_enabled;
                rfRandomMinValue.value = data.rapid_fire_random_min;
                rfRandomMinSlider.value = data.rapid_fire_random_min;
                rfRandomMaxValue.value = data.rapid_fire_random_max;
                rfRandomMaxSlider.value = data.rapid_fire_random_max;
                if (data.rapid_fire_toggle_button !== undefined) rfToggleButtonSelect.value = data.rapid_fire_toggle_button;
                if (data.require_rmb !== undefined) requireRmb.checked = data.require_rmb;
            }
            if (data.sensitivity) renderSensitivityInfo(data.sensitivity);
        }).catch(() => {});
    }

    function changeToggleButton() {
        noteLocalChange();
        fetch(apiUrl('/toggle-button'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ button: toggleButtonSelect.value })
        }).catch(() => {});
    }

    function toggleStatus() {
        noteLocalChange();
        fetch(apiUrl('/toggle'), { method: 'POST' }).then(r => r.json()).then(data => updateToggleButton(data.is_enabled)).catch(() => {});
    }

    let allGuns = [];
    let currentGun = "";

    function fetchConfigs() {
        fetch(apiUrl('/configs')).then(r => r.json()).then(data => {
            allGuns = Object.keys(data);
            if (currentGun && !allGuns.includes(currentGun)) {
                currentGun = "";
                sendAll();
            }
            filterConfigs();
            if (sensProfile) rebuildGunZoomRows();
        }).catch(() => {});
    }

    function filterConfigs() {
        const q = configSearch.value.toLowerCase();
        const prev = configsDropdown.value;
        configsDropdown.innerHTML = '<option value="">-- Select a Gun --</option>';
        for (const gun of allGuns) {
            if (!q || gun.toLowerCase().includes(q)) {
                const option = document.createElement('option');
                option.value = gun;
                option.textContent = gun;
                configsDropdown.appendChild(option);
            }
        }
        configsDropdown.value = prev;
    }

    function fetchConfigFiles() {
        fetch(apiUrl('/config-files')).then(r => r.json()).then(data => {
            const prev = configFilesDropdown.value;
            configFilesDropdown.innerHTML = '';
            for (const file of data.files) {
                const option = document.createElement('option');
                option.value = file;
                option.textContent = file.replace('.json', '');
                configFilesDropdown.appendChild(option);
            }
            configFilesDropdown.value = data.current;
            currentConfigBadge.textContent = data.current.replace('.json', '');
        }).catch(() => {});
    }

    function createConfigFile() {
        const name = newConfigNameInput.value.trim();
        if (!name) return alert('Please enter a config name.');
        fetch(apiUrl('/config-files'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: name })
        }).then(r => r.json()).then(data => {
            alert(messageFrom(data, 'Done.'));
            fetchConfigFiles();
            newConfigNameInput.value = '';
        }).catch(() => alert('Failed to create config.'));
    }

    function deleteConfigFile() {
        const selectedFile = configFilesDropdown.value;
        if (!selectedFile) return alert('Please select a config file to delete.');
        if (selectedFile === 'r6.json') return alert('Cannot delete default config.');
        if (confirm('Delete config file "' + selectedFile + '" and all its guns?')) {
            fetch(apiUrl('/config-files/' + encodeURIComponent(selectedFile)), { method: 'DELETE' }).then(r => r.json()).then(data => {
                alert(messageFrom(data, 'Done.'));
                fetchConfigFiles();
                fetchConfigs();
                loadSensitivity();
            }).catch(() => alert('Failed to delete config.'));
        }
    }

    function switchConfigFile() {
        const selectedFile = configFilesDropdown.value;
        if (!selectedFile) return alert('Please select a config file to load.');
        fetch(apiUrl('/config-files/switch'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: selectedFile })
        }).then(r => r.json()).then(data => {
            if (!data.current_config_file) return alert(messageFrom(data, 'Failed to switch config.'));
            currentConfigBadge.textContent = data.current_config_file.replace('.json', '');
            allGuns = Object.keys(data.guns);
            currentGun = "";
            sendAll();
            filterConfigs();
            configsDropdown.value = '';
            loadSensitivity();
            getStatus();
        }).catch(() => alert('Failed to switch config.'));
    }

    configFilesDropdown.onchange = switchConfigFile;
    createConfigBtn.onclick = createConfigFile;
    deleteConfigBtn.onclick = deleteConfigFile;

    configSearch.oninput = filterConfigs;

    function saveConfig() {
        const gunName = gunNameInput.value.trim();
        if (!gunName) return alert('Please enter a gun name.');
        fetch(apiUrl('/configs'), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                gun_name: gunName,
                pull_down_value: parseFloat(sliderValue.value) || 0,
                horizontal_value: parseFloat(hValue.value) || 0,
                horizontal_delay_ms: parseInt(delayValue.value) || 0,
                horizontal_duration_ms: parseInt(durationValue.value) || 0
            })
        }).then(r => r.json()).then(data => {
            alert(messageFrom(data, 'Done.'));
            currentGun = gunName;
            sendAll();
            fetchConfigs();
            gunNameInput.value = '';
        }).catch(() => alert('Failed to save config.'));
    }

    function deleteConfig() {
        const selectedGun = configsDropdown.value;
        if (!selectedGun) return alert('Please select a config to delete.');
        if (confirm('Delete config for ' + selectedGun + '?')) {
            fetch(apiUrl('/configs/' + encodeURIComponent(selectedGun)), { method: 'DELETE' }).then(r => r.json()).then(data => {
                alert(messageFrom(data, 'Done.'));
                if (currentGun === selectedGun) {
                    currentGun = "";
                    sendAll();
                }
                fetchConfigs();
            }).catch(() => alert('Failed to delete config.'));
        }
    }

    function overwriteConfig() {
        const selectedGun = configsDropdown.value;
        if (!selectedGun) return alert('Please select a config to overwrite.');
        if (confirm('Overwrite config for ' + selectedGun + ' with current values?')) {
            fetch(apiUrl('/configs'), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    gun_name: selectedGun,
                    pull_down_value: parseFloat(sliderValue.value) || 0,
                    horizontal_value: parseFloat(hValue.value) || 0,
                    horizontal_delay_ms: parseInt(delayValue.value) || 0,
                    horizontal_duration_ms: parseInt(durationValue.value) || 0
                })
            }).then(r => r.json()).then(data => {
                alert(messageFrom(data, 'Done.'));
            }).catch(() => alert('Failed to overwrite config.'));
        }
    }

    function activateConfig() {
        const selectedGun = configsDropdown.value;
        if (!selectedGun) return;
        fetch(apiUrl('/configs')).then(r => r.json()).then(data => {
            const cfg = data[selectedGun];
            let pd, hz, dl, du;
            if (typeof cfg === 'object') {
                pd = cfg.pull_down ?? 0;
                hz = cfg.horizontal ?? 0;
                dl = cfg.horizontal_delay_ms ?? 500;
                du = cfg.horizontal_duration_ms ?? 2000;
            } else {
                pd = cfg ?? 0;
                hz = 0;
                dl = 500;
                du = 2000;
            }
            sliderValue.value = pd;
            hValue.value = hz;
            delayValue.value = dl;
            durationValue.value = du;
            slider.value = Math.round(pd);
            hSlider.value = Math.round(hz);
            delaySlider.value = dl;
            durationSlider.value = du;
            currentGun = selectedGun;
            sendAll();
            getStatus();
        }).catch(() => {});
    }

    // ------------------------------------------------------------------
    // Sensitivity conversion UI
    // ------------------------------------------------------------------
    const ASPECT_OPTIONS = [
        { label: '16:9', value: 16 / 9 },
        { label: '16:10', value: 16 / 10 },
        { label: '4:3', value: 4 / 3 },
        { label: '5:4', value: 5 / 4 },
        { label: '21:9', value: 21 / 9 },
        { label: '3:2', value: 3 / 2 },
    ];
    let sensProfile = null;
    let sensMeta = null;
    let sensBuilt = false;
    let sensSaving = false;
    let sensPendingSave = false;

    function zoomLabel(zoomId) {
        if (!sensMeta) return zoomId;
        const z = sensMeta.zoom_levels.find(item => item.id === zoomId);
        return z ? z.label : zoomId;
    }

    function formatNumber(value) {
        return (Math.round(value * 100) / 100).toString();
    }

    function populateAspectSelect(select) {
        select.innerHTML = '';
        for (const opt of ASPECT_OPTIONS) {
            const option = document.createElement('option');
            option.value = String(opt.value);
            option.textContent = opt.label;
            select.appendChild(option);
        }
    }

    function setAspectSelect(select, value) {
        let best = null;
        for (const opt of ASPECT_OPTIONS) {
            if (best === null || Math.abs(opt.value - value) < Math.abs(best.value - value)) best = opt;
        }
        select.value = String(best ? best.value : ASPECT_OPTIONS[0].value);
    }

    function buildSensitivityStatic() {
        if (sensBuilt || !sensMeta) return;
        populateAspectSelect(sensEls.baseAspect);
        populateAspectSelect(sensEls.userAspect);

        sensEls.optic.innerHTML = '';
        const autoOpt = document.createElement('option');
        autoOpt.value = 'auto';
        autoOpt.textContent = 'Auto (match baseline for selected gun)';
        sensEls.optic.appendChild(autoOpt);
        for (const z of sensMeta.zoom_levels) {
            const option = document.createElement('option');
            option.value = z.id;
            option.textContent = z.calibrated_baseline
                ? z.label + ' (baseline calibrated)'
                : z.label + ' (not in baseline)';
            sensEls.optic.appendChild(option);
        }

        sensEls.otherAds.innerHTML = '';
        for (const z of sensMeta.zoom_levels) {
            if (z.id === '1.0x' || z.id === '2.5x') continue;
            const label = document.createElement('label');
            label.className = 'sens-field';
            label.textContent = z.label;
            const input = document.createElement('input');
            input.type = 'number';
            input.className = 'sens-input sens-ads-input';
            input.dataset.zoom = z.id;
            input.min = '1';
            input.max = '200';
            input.step = '1';
            input.value = '50';
            label.appendChild(input);
            sensEls.otherAds.appendChild(label);
        }
        sensBuilt = true;
    }

    function updateAdsModeVisibility() {
        const standard = sensEls.adsMode.value === 'standard';
        sensEls.adsStandardWrap.style.display = standard ? 'flex' : 'none';
        sensEls.adsAdvancedWrap.style.display = standard ? 'none' : 'grid';
    }

    function rebuildGunZoomRows() {
        if (!sensEls.gunZooms) return;
        sensEls.gunZooms.innerHTML = '';
        if (!allGuns.length) {
            const hint = document.createElement('div');
            hint.className = 'slider-hint';
            hint.textContent = 'No gun presets in this config file.';
            sensEls.gunZooms.appendChild(hint);
            return;
        }
        for (const gun of allGuns) {
            const row = document.createElement('div');
            row.className = 'gun-zoom-row';
            const name = document.createElement('span');
            name.textContent = gun;
            const select = document.createElement('select');
            select.className = 'gun-zoom-select';
            select.dataset.gun = gun;
            const isAcogDefault = sensMeta && sensMeta.assumed_acog_guns.includes(gun.toLowerCase());
            const auto = document.createElement('option');
            auto.value = '';
            auto.textContent = 'Auto (' + (isAcogDefault ? 'ACOG 2.5x' : 'Holo 1.0x') + ')';
            select.appendChild(auto);
            for (const zoom of ['1.0x', '2.5x']) {
                const option = document.createElement('option');
                option.value = zoom;
                option.textContent = zoom === '2.5x' ? 'ACOG 2.5x' : 'Holo 1.0x';
                select.appendChild(option);
            }
            let override = '';
            if (sensProfile && sensProfile.gun_zooms) {
                for (const [g, z] of Object.entries(sensProfile.gun_zooms)) {
                    if (g.toLowerCase() === gun.toLowerCase()) override = z;
                }
            }
            select.value = override;
            row.appendChild(name);
            row.appendChild(select);
            sensEls.gunZooms.appendChild(row);
        }
    }

    function fillSensitivityForm() {
        if (!sensProfile) return;
        const p = sensProfile;
        const u = p.user;
        const b = p.baseline;

        sensEls.enabled.checked = !!p.enabled;
        sensEls.dpi.value = u.dpi;
        sensEls.fov.value = u.fov;
        sensEls.hipH.value = u.hip_h;
        sensEls.hipV.value = u.hip_v;
        sensEls.adsMode.value = u.ads_mode;
        sensEls.adsStandard.value = u.ads_standard;
        sensEls.optic.value = u.zoom;
        document.querySelectorAll('.sens-ads-input').forEach(input => {
            const z = input.dataset.zoom;
            input.value = (u.ads && u.ads[z] !== undefined) ? u.ads[z] : 50;
        });
        updateAdsModeVisibility();

        sensEls.baseDpi.value = b.dpi;
        sensEls.baseFov.value = b.fov;
        sensEls.baseHipH.value = b.hip_h;
        sensEls.baseHipV.value = b.hip_v;
        sensEls.baseUnit.value = b.multiplier_unit;
        sensEls.baseXf.value = b.x_factor_aiming;
        setAspectSelect(sensEls.baseAspect, b.aspect);
        document.querySelectorAll('.sens-baseline-ads-input').forEach(input => {
            const z = input.dataset.zoom;
            input.value = (b.ads && b.ads[z] !== undefined) ? b.ads[z] : 50;
        });

        setAspectSelect(sensEls.userAspect, u.aspect);
        sensEls.trim.value = p.trim;
        sensEls.userUnit.value = u.multiplier_unit;
        sensEls.userXf.value = u.x_factor_aiming;
        rebuildGunZoomRows();
    }

    function loadSensitivity() {
        return fetch(apiUrl('/sensitivity')).then(r => r.json()).then(data => {
            sensProfile = data.profile;
            sensMeta = data.meta;
            buildSensitivityStatic();
            fillSensitivityForm();
            renderSensitivityInfo(data.info);
        }).catch(() => {});
    }

    function numValue(el) {
        return parseFloat(el.value);
    }

    function collectSensitivityForm() {
        const ads = {};
        document.querySelectorAll('.sens-ads-input').forEach(input => {
            ads[input.dataset.zoom] = numValue(input);
        });
        const baselineAds = {};
        document.querySelectorAll('.sens-baseline-ads-input').forEach(input => {
            baselineAds[input.dataset.zoom] = numValue(input);
        });
        const gunZooms = {};
        document.querySelectorAll('.gun-zoom-select').forEach(select => {
            if (select.value) gunZooms[select.dataset.gun] = select.value;
        });
        return {
            enabled: sensEls.enabled.checked,
            baseline: {
                dpi: parseInt(sensEls.baseDpi.value, 10),
                hip_h: numValue(sensEls.baseHipH),
                hip_v: numValue(sensEls.baseHipV),
                ads: baselineAds,
                fov: numValue(sensEls.baseFov),
                aspect: parseFloat(sensEls.baseAspect.value),
                multiplier_unit: numValue(sensEls.baseUnit),
                x_factor_aiming: numValue(sensEls.baseXf),
            },
            user: {
                dpi: parseInt(sensEls.dpi.value, 10),
                hip_h: numValue(sensEls.hipH),
                hip_v: numValue(sensEls.hipV),
                ads_mode: sensEls.adsMode.value,
                ads_standard: numValue(sensEls.adsStandard),
                ads: ads,
                fov: numValue(sensEls.fov),
                aspect: parseFloat(sensEls.userAspect.value),
                multiplier_unit: numValue(sensEls.userUnit),
                x_factor_aiming: numValue(sensEls.userXf),
                zoom: sensEls.optic.value,
            },
            gun_zooms: gunZooms,
            trim: numValue(sensEls.trim),
        };
    }

    function renderSensError(message) {
        sensEls.result.textContent = message;
        sensEls.result.className = 'slider-hint sens-result-warn';
    }

    function saveSensitivity() {
        if (!sensProfile) return;
        if (sensSaving) {
            sensPendingSave = true;
            return;
        }
        sensSaving = true;
        const payload = collectSensitivityForm();
        fetch(apiUrl('/sensitivity'), {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        }).then(async r => {
            const data = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(messageFrom(data, 'Could not save sensitivity settings.'));
            return data;
        }).then(data => {
            sensProfile = data.profile;
            renderSensitivityInfo(data.info);
            fetch(apiUrl('/status')).then(r => r.json()).then(renderSensitivityInfoFromStatus).catch(() => {});
        }).catch(err => {
            renderSensError(err.message || 'Could not save sensitivity settings.');
        }).finally(() => {
            sensSaving = false;
            if (sensPendingSave) {
                sensPendingSave = false;
                saveSensitivity();
            }
        });
    }

    function renderSensitivityInfoFromStatus(data) {
        if (data && data.sensitivity) renderSensitivityInfo(data.sensitivity);
    }

    function renderSensitivityInfo(info) {
        if (!info) return;
        if (!sensEls.result || !sensEls.preview) return;
        if (!info.enabled) {
            sensEls.result.textContent = 'Conversion off — recoil values are used exactly as saved in the gun config.';
            sensEls.result.className = 'slider-hint sens-result-off';
            sensEls.preview.textContent = 'Enable conversion to scale recoil values to your R6 sensitivity.';
            return;
        }
        const sx = info.scale_x;
        const sy = info.scale_y;
        const gunText = info.gun ? ' on ' + info.gun : '';
        let msg = 'Conversion active — recoil ×' + sy.toFixed(3) + ' vertical, ×' + sx.toFixed(3) +
            ' horizontal. Using ' + zoomLabel(info.user_zoom) + gunText + ' vs baseline ' + zoomLabel(info.baseline_zoom) + '.';
        let cls = 'slider-hint sens-result-active';
        if (info.user_zoom === info.baseline_zoom && (!info.gun_selected)) {
            msg += ' Select your gun preset so Auto can pick the baseline scope (currently assuming ' + zoomLabel(info.baseline_zoom) + ').';
            cls = 'slider-hint sens-result-warn';
        }
        sensEls.result.textContent = msg;
        sensEls.result.className = cls;

        const rawPull = parseFloat(sliderValue.value) || 0;
        const rawHorizontal = parseFloat(hValue.value) || 0;
        sensEls.preview.textContent = 'Current sliders: pull-down ' + formatNumber(rawPull) + ' → ' +
            formatNumber(rawPull * sy) + ', horizontal ' + formatNumber(rawHorizontal) + ' → ' +
            formatNumber(rawHorizontal * sx) + ' (applied smoothly each tick).';
    }

    function handleSensitivityChange(target) {
        if (!sensProfile) return;
        if (target.matches('input[type="number"]') && !target.checkValidity()) {
            renderSensError('Please enter a valid value for the highlighted setting.');
            return;
        }
        if (target === sensEls.adsMode) updateAdsModeVisibility();
        saveSensitivity();
    }

    document.addEventListener('change', function(event) {
        const target = event.target;
        if (!sensProfile || !target.closest || !target.closest('#tab-sensitivity')) return;
        if (target.matches('input, select')) handleSensitivityChange(target);
    });

    sensEls.dpiHelp.addEventListener('click', function() {
        if (!sensProfile) return;
        if (!sensEls.dpi.checkValidity()) {
            sensEls.dpiHint.textContent = 'Enter a valid mouse DPI first (100–32000).';
            return;
        }
        const userDpi = parseFloat(sensEls.dpi.value);
        const baseDpi = parseFloat(sensEls.baseDpi.value) || 800;
        const baseHipH = parseFloat(sensEls.baseHipH.value) || 4;
        const baseHipV = parseFloat(sensEls.baseHipV.value) || 4;
        const toHip = value => Math.min(100, Math.max(1, Math.round(value * 100) / 100));
        const recommendedH = toHip(baseHipH * baseDpi / userDpi);
        const recommendedV = toHip(baseHipV * baseDpi / userDpi);
        sensEls.hipH.value = recommendedH;
        sensEls.hipV.value = recommendedV;
        sensEls.dpiHint.textContent = 'Suggested hipfire for ' + userDpi + ' DPI: ' + formatNumber(recommendedH) +
            ' / ' + formatNumber(recommendedV) + ' (keeps ' + baseDpi + ' × ' + formatNumber(baseHipH) +
            ' turn speed). Your ADS values stay as they are. Use on both horizontal and vertical.';
        saveSensitivity();
    });

    // ------------------------------------------------------------------
    // Humanization UI
    // ------------------------------------------------------------------
    let humProfile = null;
    let humMeta = null;
    let humSimpleEdited = false;
    let humSaveTimer = null;
    let humQueue = Promise.resolve();
    let humEditVersion = 0;

    function updateHumanizationToggle(enabled) {
        if (!humEls.toggle) return;
        const on = !!enabled;
        humEls.toggle.classList.toggle('enabled', on);
        humEls.toggle.classList.toggle('disabled', !on);
        humEls.toggle.textContent = on ? 'ON' : 'OFF';
        humEls.toggle.setAttribute('aria-pressed', on ? 'true' : 'false');
    }

    function updateHumanizationPanels(mode) {
        if (!humEls.simplePanel || !humEls.advancedPanel) return;
        const advanced = mode === 'advanced';
        humEls.simplePanel.hidden = advanced;
        humEls.advancedPanel.hidden = !advanced;
        humEls.modeSimple.classList.toggle('active', !advanced);
        humEls.modeAdvanced.classList.toggle('active', advanced);
        humEls.modeSimple.setAttribute('aria-pressed', (!advanced).toString());
        humEls.modeAdvanced.setAttribute('aria-pressed', advanced.toString());
        if (humEls.modeHint) {
            humEls.modeHint.textContent = advanced
                ? 'Advanced mode: separate vertical/horizontal movement jitter and the resample interval.'
                : 'Simple mode: one movement jitter slider sets both axes together.';
        }
    }

    function setHumanizationPair(slider, number, value) {
        number.value = value;
        slider.value = value;
    }

    function fillHumanizationForm(profile) {
        if (!profile || !humEls.toggle) return;
        humProfile = profile;
        updateHumanizationToggle(profile.enabled);
        updateHumanizationPanels(profile.mode);
        const v = Number(profile.vertical_jitter_pct);
        const h = Number(profile.horizontal_jitter_pct);
        const avg = Math.round(((v + h) / 2) * 100) / 100;
        setHumanizationPair(humEls.movementSlider, humEls.movementValue, avg);
        setHumanizationPair(humEls.verticalSlider, humEls.verticalValue, profile.vertical_jitter_pct);
        setHumanizationPair(humEls.horizontalSlider, humEls.horizontalValue, profile.horizontal_jitter_pct);
        setHumanizationPair(humEls.timingSlider, humEls.timingValue, profile.timing_jitter_pct);
        setHumanizationPair(humEls.intervalSlider, humEls.intervalValue, profile.variation_interval_ms);
        humEls.seed.value = profile.seed;
        renderHumanizationStatus(profile);
    }

    function collectHumanizationForm() {
        if (!humProfile) return null;
        const mode = humProfile.mode === 'advanced' ? 'advanced' : 'simple';
        const numberFields = mode === 'advanced'
            ? [humEls.verticalValue, humEls.horizontalValue, humEls.timingValue, humEls.intervalValue]
            : (humSimpleEdited
                ? [humEls.movementValue, humEls.timingValue, humEls.intervalValue]
                : [humEls.verticalValue, humEls.horizontalValue, humEls.timingValue, humEls.intervalValue]);
        for (const el of numberFields) {
            if (!el || el.value === '' || !el.checkValidity()) return null;
        }
        if (!humEls.seed.value || !humEls.seed.checkValidity()) return null;
        const seed = Number(humEls.seed.value);
        const interval = Number(humEls.intervalValue.value);
        const timing = Number(humEls.timingValue.value);
        let vertical = Number(humEls.verticalValue.value);
        let horizontal = Number(humEls.horizontalValue.value);
        if (mode === 'simple' && humSimpleEdited) {
            vertical = Number(humEls.movementValue.value);
            horizontal = vertical;
        }
        if (![vertical, horizontal, timing, interval, seed].every(Number.isFinite)) return null;
        if (!Number.isInteger(seed) || !Number.isInteger(interval)) return null;
        if (seed < 0 || seed > 2147483647) return null;
        if (interval < 20 || interval > 1000) return null;
        for (const pct of [vertical, horizontal, timing]) {
            if (pct < 0 || pct > 50) return null;
        }
        return {
            enabled: !!humProfile.enabled,
            mode: mode,
            vertical_jitter_pct: vertical,
            horizontal_jitter_pct: horizontal,
            timing_jitter_pct: timing,
            variation_interval_ms: interval,
            seed: seed,
        };
    }

    function renderHumanizationStatus(profile) {
        if (!humEls.status || !profile) return;
        if (!profile.enabled) {
            humEls.status.textContent = 'Humanization is off — input uses the exact saved recoil and rapid-fire settings.';
            humEls.status.className = 'sens-preview sens-result-off';
            return;
        }
        const v = Number(profile.vertical_jitter_pct);
        const h = Number(profile.horizontal_jitter_pct);
        const t = Number(profile.timing_jitter_pct);
        if (!(v > 0 || h > 0 || t > 0)) {
            humEls.status.textContent = 'Humanization is on, but all variation is 0% — behavior matches disabled. Seed ' + profile.seed + '.';
            humEls.status.className = 'sens-preview sens-result-warn';
            return;
        }
        humEls.status.textContent = 'Humanization active — movement ±' + formatNumber(v) + '% vertical / ±' +
            formatNumber(h) + '% horizontal (resample ' + profile.variation_interval_ms +
            ' ms), rapid-fire timing ±' + formatNumber(t) + '%, seed ' + profile.seed +
            '. Applies while recoil or rapid fire is active.';
        humEls.status.className = 'sens-preview sens-result-active';
    }

    function showHumanizationMessage(text) {
        if (humEls.message) humEls.message.textContent = text || '';
    }

    function enqueueHumanization(task) {
        humQueue = humQueue.then(task, task).catch(err => {
            showHumanizationMessage(
                err && err.message ? err.message : 'Could not save humanization settings.'
            );
        });
    }

    function humanizationFetchJson(url, options, fallbackError) {
        return fetch(apiUrl(url), options).then(async r => {
            const data = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(messageFrom(data, fallbackError));
            return data;
        });
    }

    function saveHumanization() {
        if (!humProfile) return;
        const payload = collectHumanizationForm();
        if (!payload) {
            showHumanizationMessage('Please enter a valid value within the allowed range.');
            return;
        }
        showHumanizationMessage('');
        const version = humEditVersion;
        enqueueHumanization(() => humanizationFetchJson('/humanization', {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        }, 'Could not save humanization settings.').then(data => {
            if (data.meta) humMeta = data.meta;
            if (version === humEditVersion) {
                humProfile = data.profile;
                renderHumanizationStatus(data.profile);
            }
        }));
    }

    function saveHumanizationNow() {
        if (humSaveTimer) {
            clearTimeout(humSaveTimer);
            humSaveTimer = null;
        }
        saveHumanization();
    }

    function scheduleHumanizationSave() {
        if (humSaveTimer) clearTimeout(humSaveTimer);
        humSaveTimer = setTimeout(function() {
            humSaveTimer = null;
            saveHumanization();
        }, 150);
    }

    function onHumanizationEdit() {
        if (!humProfile) return;
        humEditVersion++;
        const payload = collectHumanizationForm();
        if (!payload) {
            showHumanizationMessage('Please enter a valid value within the allowed range.');
            return;
        }
        showHumanizationMessage('');
        renderHumanizationStatus(payload);
        scheduleHumanizationSave();
    }

    function bindHumanizationPair(slider, number, onLocalChange) {
        slider.addEventListener('input', function() {
            number.value = slider.value;
            if (onLocalChange) onLocalChange();
            onHumanizationEdit();
        });
        number.addEventListener('input', function() {
            const value = parseFloat(number.value);
            if (number.value !== '' && Number.isFinite(value) && number.checkValidity()) {
                slider.value = number.value;
            }
            if (onLocalChange) onLocalChange();
            onHumanizationEdit();
        });
    }

    function randomHumanizationSeed() {
        if (window.crypto && typeof window.crypto.getRandomValues === 'function') {
            const values = new Uint32Array(1);
            window.crypto.getRandomValues(values);
            return values[0] % 2147483647;
        }
        return Math.floor(Math.random() * 2147483647);
    }

    function switchHumanizationMode(mode) {
        if (!humProfile || humProfile.mode === mode) return;
        if (mode === 'advanced') {
            if (humSimpleEdited) {
                const v = parseFloat(humEls.movementValue.value);
                if (Number.isFinite(v)) {
                    setHumanizationPair(humEls.verticalSlider, humEls.verticalValue, v);
                    setHumanizationPair(humEls.horizontalSlider, humEls.horizontalValue, v);
                }
            }
        } else {
            humSimpleEdited = false;
            const v = parseFloat(humEls.verticalValue.value);
            const h = parseFloat(humEls.horizontalValue.value);
            if (Number.isFinite(v) && Number.isFinite(h) &&
                humEls.verticalValue.checkValidity() && humEls.horizontalValue.checkValidity()) {
                const avg = Math.round(((v + h) / 2) * 100) / 100;
                setHumanizationPair(humEls.movementSlider, humEls.movementValue, avg);
            }
        }
        humProfile.mode = mode;
        humEditVersion++;
        updateHumanizationPanels(mode);
        const payload = collectHumanizationForm();
        if (!payload) {
            showHumanizationMessage('Please enter a valid value within the allowed range.');
            return;
        }
        showHumanizationMessage('');
        renderHumanizationStatus(payload);
        saveHumanizationNow();
    }

    function resetHumanization() {
        if (!humProfile) return;
        if (humSaveTimer) {
            clearTimeout(humSaveTimer);
            humSaveTimer = null;
        }
        humEditVersion++;
        const version = humEditVersion;
        showHumanizationMessage('');
        enqueueHumanization(() => humanizationFetchJson('/humanization/reset', {
            method: 'POST'
        }, 'Could not reset humanization settings.').then(data => {
            if (data.meta) humMeta = data.meta;
            if (version === humEditVersion) {
                humSimpleEdited = false;
                fillHumanizationForm(data.profile);
                showHumanizationMessage('');
            }
        }));
    }

    function loadHumanization() {
        return fetch(apiUrl('/humanization')).then(r => r.json()).then(data => {
            if (!data || !data.profile) return;
            humMeta = data.meta || null;
            humSimpleEdited = false;
            fillHumanizationForm(data.profile);
        }).catch(() => {});
    }

    if (humEls.toggle) {
        bindHumanizationPair(humEls.movementSlider, humEls.movementValue, () => { humSimpleEdited = true; });
        bindHumanizationPair(humEls.verticalSlider, humEls.verticalValue);
        bindHumanizationPair(humEls.horizontalSlider, humEls.horizontalValue);
        bindHumanizationPair(humEls.timingSlider, humEls.timingValue);
        bindHumanizationPair(humEls.intervalSlider, humEls.intervalValue);

        humEls.seed.addEventListener('input', onHumanizationEdit);

        humEls.toggle.addEventListener('click', function() {
            if (!humProfile) return;
            const next = !humProfile.enabled;
            humProfile.enabled = next;
            humEditVersion++;
            updateHumanizationToggle(next);
            const payload = collectHumanizationForm();
            if (!payload) {
                showHumanizationMessage('Please enter a valid value within the allowed range.');
                return;
            }
            showHumanizationMessage('');
            renderHumanizationStatus(payload);
            saveHumanizationNow();
        });

        humEls.modeSimple.addEventListener('click', function() {
            switchHumanizationMode('simple');
        });
        humEls.modeAdvanced.addEventListener('click', function() {
            switchHumanizationMode('advanced');
        });

        humEls.newSeed.addEventListener('click', function() {
            if (!humProfile) return;
            let next = randomHumanizationSeed();
            if (String(next) === humEls.seed.value) {
                next = (next + 1) % 2147483647;
            }
            humEls.seed.value = String(next);
            humEditVersion++;
            const payload = collectHumanizationForm();
            if (!payload) {
                onHumanizationEdit();
                return;
            }
            showHumanizationMessage('');
            renderHumanizationStatus(payload);
            saveHumanizationNow();
        });

        humEls.reset.addEventListener('click', resetHumanization);
    }

    (async function init() {
        await bootstrapAuth();
        await getStatus();  // load persisted settings before the WS opens and sends state
        connectWs();
        fetchConfigs();
        fetchConfigFiles();
        loadSensitivity();
        loadHumanization();
        setInterval(getStatus, 500);
    })();
});
