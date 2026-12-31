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

    (async function init() {
        await bootstrapAuth();
        await getStatus();  // load persisted settings before the WS opens and sends state
        connectWs();
        fetchConfigs();
        fetchConfigFiles();
        loadSensitivity();
        setInterval(getStatus, 500);
    })();
});
