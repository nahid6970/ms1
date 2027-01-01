// Movies page functions
function toggleMoviesNavDropdown(event) {
    if (event) event.preventDefault();
    const menu = document.getElementById('moviesNavMenu');
    if (menu) menu.classList.toggle('show');
}

function closeMoviesNavDropdown() {
    const menu = document.getElementById('moviesNavMenu');
    if (menu) menu.classList.remove('show');
}

let movieFilterState = JSON.parse(localStorage.getItem('movieLibraryFilters') || '{}');

function toggleMovieFilterMenu(event) {
    event?.stopPropagation();
    const menu = document.getElementById('movieFilterMenuDropdown');
    const button = document.querySelector('.filter-menu-button');
    if (!menu) return;
    menu.classList.toggle('show');
    button?.classList.toggle('active', menu.classList.contains('show'));
    button?.setAttribute('aria-expanded', menu.classList.contains('show'));
}

function closeMovieFilterMenu() {
    document.getElementById('movieFilterMenuDropdown')?.classList.remove('show');
    const button = document.querySelector('.filter-menu-button');
    button?.classList.remove('active');
    button?.setAttribute('aria-expanded', 'false');
}

function updateMovieFilterUi() {
    document.querySelectorAll('[data-movie-filter]').forEach(input => { input.checked = !!movieFilterState[input.dataset.movieFilter]; });
    const category = document.getElementById('movieCategoryFilter');
    if (category) category.value = movieFilterState.category || '';
    const count = Object.values(movieFilterState).filter(Boolean).length;
    const badge = document.getElementById('movieFilterCount');
    if (badge) { badge.textContent = count; badge.hidden = !count; }
}

function applyMovieFilters(query) {
    const searchQuery = String(query ?? document.getElementById('movieSearch')?.value ?? '').toLowerCase().trim();
    const now = new Date();
    const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
    document.querySelectorAll('.movie-card').forEach(card => {
        const title = (card.dataset.title || '').toLowerCase();
        const year = (card.dataset.year || '').toLowerCase();
        const matchesSearch = !searchQuery || title.includes(searchQuery) || year.includes(searchQuery);
        const hasDigital = !!card.dataset.digitalRelease;
        const hasPastDigital = hasDigital && card.dataset.digitalRelease <= today;
        const isFutureTheatrical = !!card.dataset.releaseDate && card.dataset.releaseDate > today;
        const matchesFilters = (!movieFilterState.hideWatched || card.dataset.watched !== 'true')
            && (!movieFilterState.hideArchived || card.dataset.archived !== 'true')
            && (!movieFilterState.onlyDigital || hasDigital)
            && (!movieFilterState.onlyPastDigital || hasPastDigital)
            && (!movieFilterState.onlyPendingDigital || !hasDigital)
            && (!movieFilterState.hideFutureTheatrical || !isFutureTheatrical)
            && (!movieFilterState.category || (card.dataset.category || '') === movieFilterState.category);
        card.classList.toggle('filter-hidden', !(matchesSearch && matchesFilters));
        card.style.display = matchesSearch ? (searchQuery ? 'flex' : '') : 'none';
    });
    const searchClear = document.getElementById('movieSearchClear');
    if (searchClear) searchClear.style.display = searchQuery ? 'inline-flex' : 'none';
}

function resetMovieFilters() {
    movieFilterState = {};
    localStorage.removeItem('movieLibraryFilters');
    updateMovieFilterUi();
    applyMovieFilters();
}

function initializeMovieFilters() {
    const category = document.getElementById('movieCategoryFilter');
    if (category) {
        [...new Set([...document.querySelectorAll('.movie-card')].map(card => card.dataset.category).filter(Boolean))]
            .sort((a, b) => a.localeCompare(b))
            .forEach(value => category.insertAdjacentHTML('beforeend', `<option value="${value.replace(/&/g, '&amp;').replace(/"/g, '&quot;')}">${value}</option>`));
        category.addEventListener('change', () => {
            movieFilterState.category = category.value;
            if (!category.value) delete movieFilterState.category;
            localStorage.setItem('movieLibraryFilters', JSON.stringify(movieFilterState));
            updateMovieFilterUi();
            applyMovieFilters();
        });
    }
    document.querySelectorAll('[data-movie-filter]').forEach(input => input.addEventListener('change', () => {
        movieFilterState[input.dataset.movieFilter] = input.checked;
        localStorage.setItem('movieLibraryFilters', JSON.stringify(movieFilterState));
        updateMovieFilterUi();
        applyMovieFilters();
    }));
    updateMovieFilterUi();
    applyMovieFilters();
}
function openAddMovieModal() {
    document.getElementById('addMovieModal').style.display = 'block';
    document.body.classList.add('modal-open');
}

function closeAddMovieModal() {
    document.getElementById('addMovieModal').style.display = 'none';
    document.body.classList.remove('modal-open');
}

function closeEditMovieModal() {
    document.getElementById('editMovieModal').style.display = 'none';
    document.body.classList.remove('modal-open');
}

async function openEditMovieModal(movieId) {
    const response = await fetch(`/api/movie/${movieId}`);
    const movie = await response.json();

    document.getElementById('editMovieId').value = movie.id;
    document.getElementById('editMovieTitle').value = movie.title;
    document.getElementById('editMovieYear').value = movie.year || '';
    document.getElementById('editMovieReleaseDate').value = movie.release_date || '';
    document.getElementById('editMovieCategory').value = movie.category || '';
    document.getElementById('editMovieCoverImage').value = movie.cover_image || '';
    document.getElementById('editMovieDirectoryPath').value = movie.directory_path || '';
    document.getElementById('editMovieStatus').value = movie.status || 'Downloaded';

    // Set the rating radio button
    const ratingRadios = document.querySelectorAll('#editMovieModal input[name="rating"]');
    ratingRadios.forEach(radio => {
        radio.checked = false;
    });
    if (movie.rating !== null && movie.rating !== undefined && movie.rating !== '') {
        ratingRadios.forEach(radio => {
            if (radio.value === String(movie.rating)) {
                radio.checked = true;
            }
        });
    }

    // Save scroll position before opening modal
    localStorage.setItem('scrollPosition', window.scrollY);

    document.getElementById('editMovieModal').style.display = 'block';
    document.body.classList.add('modal-open');
}

async function syncRadarrMovies(event) {
    if (event) event.preventDefault();
    const btn = document.querySelector('.radarr-sync-button');
    const originalHTML = btn.innerHTML;

    btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="spin"><polyline points="23 4 23 10 18 10"></polyline><polyline points="1 20 1 14 6 14"></polyline><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>';
    btn.style.pointerEvents = 'none';

    try {
        const response = await fetch('/api/radarr/sync', { method: 'POST' });
        const data = await response.json();
        if (data.success) {
            alert(data.message);
            location.reload();
        } else {
            alert('Sync failed: ' + data.message);
            btn.innerHTML = originalHTML;
            btn.style.pointerEvents = 'auto';
        }
    } catch (error) {
        console.error('Error syncing Radarr:', error);
        alert('Error syncing with Radarr');
        btn.innerHTML = originalHTML;
        btn.style.pointerEvents = 'auto';
    }
}

async function refreshMovieMetadata(event, movieId, btn) {
    if (event) event.stopPropagation();
    const originalHTML = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="spin"><polyline points="23 4 23 10 17 10"></polyline><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"></path></svg>';
    btn.title = 'Updating metadata...';
    try {
        const response = await fetch(`/api/movie/${movieId}/refresh-metadata`, { method: 'POST' });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || 'Unable to update metadata');
        location.reload();
    } catch (error) {
        console.error('Error refreshing movie metadata:', error);
        alert(error.message || 'Error updating movie metadata');
        btn.innerHTML = originalHTML;
        btn.disabled = false;
        btn.title = 'Update metadata from TMDb';
    }
}

async function toggleMovieWatched(movieId, btn) {
    try {
        const response = await fetch(`/api/movie/${movieId}/watched`, { method: 'POST' });
        const data = await response.json();
        if (data.success) {
            const card = btn.closest('.movie-card');
            card.dataset.watched = data.watched ? 'true' : 'false';
            const statusEl = card.querySelector('.movie-status');
            if (data.watched) {
                card.classList.add('completed');
                statusEl.textContent = 'Watched';
                statusEl.classList.add('all-episodes-watched');
                statusEl.classList.remove('no-episodes-watched');
                btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>';
                btn.title = 'Mark Unwatched';
            } else {
                card.classList.remove('completed');
                statusEl.textContent = 'Unwatched';
                statusEl.classList.remove('all-episodes-watched');
                statusEl.classList.add('no-episodes-watched');
                btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>';
                btn.title = 'Mark Watched';
            }
            applyMovieFilters();
        }
    } catch (error) {
        console.error('Error toggling movie watched:', error);
    }
}

async function toggleMovieArchive(movieId, btn) {
    try {
        const response = await fetch(`/api/movie/${movieId}/archive`, { method: 'POST' });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || 'Unable to update archive state');
        const card = btn.closest('.movie-card');
        if (!card) return;
        card.dataset.archived = data.archived ? 'true' : 'false';
        btn.title = data.archived ? 'Unarchive movie' : 'Archive movie';
        btn.setAttribute('aria-label', btn.title);
        const view = new URLSearchParams(window.location.search).get('view') || 'all';
        if ((data.archived && view !== 'archived') || (!data.archived && view === 'archived')) card.remove();
    } catch (error) {
        console.error('Error toggling movie archive:', error);
    }
}

async function deleteMovie(movieId, btn) {
    if (confirm('Are you sure you want to delete this movie?')) {
        try {
            const response = await fetch(`/api/movie/${movieId}/delete`, { method: 'POST' });
            const data = await response.json();
            if (data.success) {
                const card = btn.closest('.movie-card');
                card.style.opacity = '0.4';
                card.style.pointerEvents = 'none';
                setTimeout(() => card.remove(), 400);
            }
        } catch (error) {
            console.error('Error deleting movie:', error);
        }
    }
}

function escapeMovieScheduleText(value) {
    return String(value || '').replace(/[&<>'"]/g, character => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
    }[character]));
}

function formatMovieScheduleElapsed(timestamp) {
    const elapsed = Date.now() - new Date(timestamp).getTime();
    if (!Number.isFinite(elapsed) || elapsed < 60000) return 'just now';
    const minutes = Math.floor(elapsed / 60000);
    const days = Math.floor(minutes / 1440);
    const hours = Math.floor((minutes % 1440) / 60);
    const rest = minutes % 60;
    return [days ? `${days}d` : '', hours ? `${hours}h` : '', rest || (!days && !hours) ? `${rest}m` : ''].filter(Boolean).join(' ');
}

function formatMovieNextRun(timestamp) {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    if (Number.isNaN(date.getTime())) return '';
    return `Next: ${date.toLocaleDateString(undefined, {day: '2-digit', month: 'short', year: 'numeric'})} ${date.toLocaleTimeString(undefined, {hour: 'numeric', minute: '2-digit'})}`;
}

function filterMovieMetadataSchedules(query) {
    const value = String(query || '').trim().toLocaleLowerCase();
    document.querySelectorAll('#movieMetadataList .scheduled-update-row').forEach(row => {
        row.hidden = !!value && !(row.dataset.searchTitle || '').includes(value);
    });
}

async function loadMovieMetadataSchedules() {
    const list = document.getElementById('movieMetadataList');
    if (!list) return;
    list.innerHTML = '<p class="schedule-empty">Loading movie schedules...</p>';
    try {
        const response = await fetch('/api/movie-schedules');
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || 'Unable to load movie schedules');
        const rows = data.schedules.map(schedule => {
            const result = schedule.last_run_result;
            let resultHtml = schedule.completed
                ? `<span class="movie-schedule-release">✓ Digital: ${escapeMovieScheduleText(schedule.digital_release_date)}</span>`
                : '<span class="scheduled-update-disabled">Waiting for digital release</span>';
            if (result && result.error) resultHtml = `<span class="schedule-last-run error">✗ ${escapeMovieScheduleText(result.error)}</span>`;
            else if (result && result.timestamp && !schedule.completed) resultHtml = `<span class="schedule-last-run ok">✓ ${formatMovieScheduleElapsed(result.timestamp)}</span>`;
            const nextRunHtml = !schedule.completed && schedule.next_run
                ? `<span class="movie-schedule-next">${formatMovieNextRun(schedule.next_run)}</span>`
                : '';
            const disabled = schedule.completed || !schedule.tmdb_id ? 'disabled' : '';
            return `
            <div class="scheduled-update-row" data-search-title="${escapeMovieScheduleText(schedule.title).toLocaleLowerCase()}">
                <div class="scheduled-update-info">
                    <span class="scheduled-update-title">${escapeMovieScheduleText(schedule.title)}</span>
                    <div class="scheduled-update-meta">${nextRunHtml}${resultHtml}</div>
                </div>
                <div class="schedule-row-actions">
                    <select class="schedule-row-frequency" data-movie-id="${schedule.movie_id}" aria-label="Metadata frequency for ${escapeMovieScheduleText(schedule.title)}" ${disabled}>
                        <option value="none" ${!schedule.update_time ? 'selected' : ''}>None</option>
                        <option value="daily" ${schedule.update_time && schedule.frequency === 'daily' ? 'selected' : ''}>Daily</option>
                        <option value="weekly" ${schedule.update_time && schedule.frequency === 'weekly' ? 'selected' : ''}>Weekly</option>
                        <option value="monthly" ${schedule.update_time && schedule.frequency === 'monthly' ? 'selected' : ''}>Monthly</option>
                    </select>
                    <button class="schedule-run-btn" onclick="runMovieMetadataNow(${schedule.movie_id}, this)" title="Check metadata now" ${disabled}>
                        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="5 3 19 12 5 21 5 3"></polygon></svg>
                    </button>
                </div>
            </div>`;
        }).join('') || '<p class="schedule-empty">No movies found.</p>';
        list.innerHTML = rows;
        const search = document.getElementById('movieMetadataSearch');
        if (search) filterMovieMetadataSchedules(search.value);
    } catch (error) {
        list.innerHTML = `<p class="schedule-empty">${escapeMovieScheduleText(error.message)}</p>`;
    }
}

async function openMovieMetadataModal() {
    const modal = document.getElementById('movieMetadataModal');
    if (!modal) return;
    modal.style.display = 'block';
    document.body.classList.add('modal-open');
    await loadMovieMetadataSchedules();
}

function closeMovieMetadataModal() {
    const modal = document.getElementById('movieMetadataModal');
    if (modal) modal.style.display = 'none';
    document.body.classList.remove('modal-open');
}

async function applyMovieMetadataSchedule() {
    const status = document.getElementById('movieMetadataStatus');
    const button = document.getElementById('applyMovieMetadataScheduleBtn');
    const schedules = [...document.querySelectorAll('#movieMetadataList .schedule-row-frequency:not(:disabled)')]
        .map(select => ({movie_id: select.dataset.movieId, frequency: select.value}));
    if (button) button.disabled = true;
    if (status) status.textContent = '';
    try {
        const response = await fetch('/api/movie-schedules/bulk', {
            method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({schedules})
        });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || 'Unable to save movie schedules');
        if (status) status.textContent = `Rescheduled ${data.updated} movie${data.updated === 1 ? '' : 's'}.`;
        await loadMovieMetadataSchedules();
    } catch (error) {
        if (status) status.textContent = error.message;
    } finally {
        if (button) button.disabled = false;
    }
}

async function randomizeMovieSchedules() {
    const button = document.getElementById('randomizeMoviesBtn');
    const status = document.getElementById('randomMovieScheduleStatus');
    const movieFrequency = document.getElementById('randomMovieFrequency')?.value || 'monthly';
    if (button) {
        button.disabled = true;
        button.textContent = 'WORKING';
    }
    if (status) status.textContent = '';
    try {
        const response = await fetch('/api/schedules/randomize', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({target: 'movies', movie_frequency: movieFrequency})
        });
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || 'Unable to randomize movie schedules');
        if (status) status.textContent = `Randomized ${data.movies_updated} movies.`;
        await loadMovieMetadataSchedules();
    } catch (error) {
        if (status) status.textContent = error.message;
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = 'RANDOMIZE MOVIES';
        }
    }
}

function openRandomMovieScheduleOptions() {
    const modal = document.getElementById('randomMovieScheduleOptionsModal');
    if (modal) modal.style.display = 'block';
    document.body.classList.add('modal-open');
}

function closeRandomMovieScheduleOptions() {
    const modal = document.getElementById('randomMovieScheduleOptionsModal');
    if (modal) modal.style.display = 'none';
    if (document.getElementById('movieMetadataModal')?.style.display !== 'block') {
        document.body.classList.remove('modal-open');
    }
}

async function runMovieMetadataNow(movieId, button) {
    if (button) button.disabled = true;
    try {
        const response = await fetch(`/api/movie/${movieId}/metadata/run_scheduled`, {method: 'POST'});
        const data = await response.json();
        if (!response.ok || !data.success) throw new Error(data.message || 'Metadata update failed');
        await loadMovieMetadataSchedules();
    } catch (error) {
        alert(error.message);
        if (button) button.disabled = false;
    }
}

function openMovieFolder(event, movieId) {
    event.preventDefault();

    fetch(`/api/movie/${movieId}/open_folder`)
        .then(response => response.json())
        .then(data => {
            if (!data.success) {
                alert(`Failed to open folder: ${data.message}`);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Failed to open folder due to network error');
        });
}

document.addEventListener('DOMContentLoaded', () => {
    // Add movie form
    const addForm = document.getElementById('addMovieForm');
    if (addForm) {
        addForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(addForm);
            try {
                const response = await fetch('/api/movies/add', { method: 'POST', body: formData });
                const data = await response.json();
                if (data.success) {
                    location.reload();
                } else {
                    alert('Failed to add movie');
                }
            } catch (error) {
                console.error('Error adding movie:', error);
                alert('Error adding movie');
            }
        });
    }

    // Edit movie form
    const editForm = document.getElementById('editMovieForm');
    if (editForm) {
        editForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const movieId = document.getElementById('editMovieId').value;
            const formData = new FormData(editForm);
            try {
                const response = await fetch(`/api/movie/${movieId}`, { method: 'POST', body: formData });
                const data = await response.json();
                if (data.success) {
                    location.reload();
                } else {
                    alert('Failed to save movie');
                }
            } catch (error) {
                console.error('Error saving movie:', error);
                alert('Error saving movie');
            }
        });
    }

    // Live search for movies
    const searchInput = document.getElementById('movieSearch');
    const searchClear = document.getElementById('movieSearchClear');

    if (searchInput) {
        searchInput.addEventListener('input', function(e) {
            applyMovieFilters(e.target.value);
        });
    }

    if (searchClear) {
        searchClear.addEventListener('click', function() {
            searchInput.value = '';
            applyMovieFilters('');
            searchInput.focus();
        });
    }

    initializeMovieFilters();

    // Close movie modals when clicking outside
    document.addEventListener('click', (event) => {
        const moviesNav = document.getElementById('moviesNavDropdown');
        if (moviesNav && !moviesNav.contains(event.target)) closeMoviesNavDropdown();
        const filterContainer = document.querySelector('.filter-menu-container');
        if (filterContainer && !filterContainer.contains(event.target)) closeMovieFilterMenu();
        const addMovieModal = document.getElementById('addMovieModal');
        const editMovieModal = document.getElementById('editMovieModal');
        const movieMetadataModal = document.getElementById('movieMetadataModal');
        const randomMovieModal = document.getElementById('randomMovieScheduleOptionsModal');
        if (event.target == addMovieModal) {
            closeAddMovieModal();
        } else if (event.target == editMovieModal) {
            closeEditMovieModal();
        } else if (event.target == randomMovieModal) {
            closeRandomMovieScheduleOptions();
        } else if (event.target == movieMetadataModal) {
            closeMovieMetadataModal();
        }
    });

    document.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape') return;
        if (document.getElementById('randomMovieScheduleOptionsModal')?.style.display === 'block') return closeRandomMovieScheduleOptions();
        if (document.getElementById('movieMetadataModal')?.style.display === 'block') return closeMovieMetadataModal();
        if (document.getElementById('editMovieModal')?.style.display === 'block') return closeEditMovieModal();
        if (document.getElementById('addMovieModal')?.style.display === 'block') return closeAddMovieModal();
    });

    const movieMetadataSearch = document.getElementById('movieMetadataSearch');
    if (movieMetadataSearch) movieMetadataSearch.addEventListener('input', event => filterMovieMetadataSchedules(event.target.value));
});
