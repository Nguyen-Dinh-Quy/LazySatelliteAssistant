""" Frontend module """
import streamlit as st
import folium
from folium.plugins import Draw 
from streamlit_folium import st_folium
import pandas as pd
from s1_s2_gedi.config import Config
from s1_s2_gedi.presets import bbox_area
from s1_s2_gedi.auth import (init_ee, get_project, save_hf_token, save_project,
                             get_hf_token, drive_service, hf_api, get_hf_repo_id, save_hf_repo_id, hf_owns_repo)
from s1_s2_gedi.presets import all_sites, site_from_bbox, save_new_region
from s1_s2_gedi.pipeline import Job, start_job, refresh_job, finish_job, job_history
from s1_s2_gedi.settings import PersonalSettings as PS

st.set_page_config(page_title = 'LazySatelliteAssistant', layout = 'wide', page_icon ="🦈")
if 'ee_ok' not in st.session_state:
    saved = get_project()
    if saved:
        try:
            init_ee(saved)
            st.session_state['ee_ok'] = True
        except Exception as e:
            st.session_state['ee_ok'] = False 
    else:
        st.session_state['ee_ok'] = False

@st.cache_resource
def get_drive():
    return drive_service()

@st.cache_resource
def get_hf():
    return hf_api()

@st.cache_data(show_spinner = False)
def owns_repo(repo_id: str) -> bool:
    # cached per repo ID so whoami isn't called on every rerun; cleared when the token changes
    return hf_owns_repo(get_hf(), repo_id)

with st.sidebar:
    st.header('Earth Engine')
    project = st.text_input('Earth Engine project',
                            value = get_project() or '')
    if not st.session_state['ee_ok']:
        if st.button('Sign in and save', use_container_width = True):
            try:
                init_ee(project, interactive = True)
                save_project(project)
                get_drive.clear()
                st.session_state['ee_ok'] = ok = True
            except Exception as e:
                st.error(str(e))
                ok = False
            if ok:
                st.rerun()

    if st.session_state['ee_ok']:
        st.success('Signed in')
    else:
        st.warning('Not signed in')

    st.header('Hugging Face')
    token = st.text_input('Access token (write)', type = 'password')
    if st.button('Save token', use_container_width = True):
        try:
            save_hf_token(token)
            get_hf.clear()
            owns_repo.clear()
            st.success('Token saved')
        except Exception as e: 
            st.error(str(e))
    if get_hf_token():
        st.success('Token found')
    else:
        st.warning('No token')
    repo_id = st.text_input('Dataset repo (username/repo-name)', value = get_hf_repo_id())
    if st.button('Save repo', use_container_width = True, disabled = not get_hf_token()):
        try:
            save_hf_repo_id(repo_id, get_hf())
            st.success('Repo saved')
        except Exception as e:
            st.error(str(e))
    if get_hf_token():
        try:
            mode = 'uploads directly' if owns_repo(get_hf_repo_id()) else 'opens pull requests'
            st.caption(f'Uploading to {get_hf_repo_id()} ({mode})')
        except Exception:
            pass

    # Personal settings: locked once exports were started (this session, or a saved job for the site)
    st.header('Settings')
    site_has_job = 'site' in st.session_state and Job.load_job(st.session_state['site']) is not None
    locked = st.session_state.get('job_started', False) or site_has_job
    if locked:
        st.caption('Locked: exports have been started for this site.')
    with st.form('settings', border = False):
        new_values = {
            'S2_MAX_CLOUD': st.number_input('S2 max cloud (%)', 0.0, 100.0, PS.get_s2_max_cloud(), 1.0, disabled = locked),
            'MIN_SENSITIVITY': st.number_input('GEDI min sensitivity', 0.0, 1.0, PS.get_min_sensitivity(), 0.01, disabled = locked),
            'MANGROVE_MIN_FRACTION': st.number_input('Mangrove min fraction', 0.0, 1.0, PS.get_mangrove_min_fraction(), 0.05, disabled = locked),
            'WETLAND_MIN_FRACTION': st.number_input('Wetland min fraction', 0.0, 1.0, PS.get_wetland_min_fraction(), 0.05, disabled = locked),
            'UPLAND_MIN_FRACTION': st.number_input('Upland tropical min fraction', 0.0, 1.0, PS.get_upland_min_fraction(), 0.05, disabled = locked),
            'MAX_SITE_KM2': st.number_input('Max site area (km2)', 1.0, None, PS.get_max_site_km2(), 100.0, disabled = locked),
            'TILE_KM2': st.number_input('Tile area (km2)', 1.0, None, PS.get_tile_km2(), 100.0, disabled = locked),
            'MIN_PIECE_MANGROVE_KM2': st.number_input('Min mangrove per piece (km2)', 0.0, None, PS.get_min_piece_mangrove_km2(), 1.0, disabled = locked),
            'MIN_PIECE_UPLAND_KM2': st.number_input('Min upland tropical per piece (km2)', 0.0, None, PS.get_min_piece_upland_km2(), 1.0, disabled = locked),
            'MIN_PIECE_WETLAND_KM2': st.number_input('Min wetland per piece (km2)', 0.0, None, PS.get_min_piece_wetland_km2(), 1.0, disabled = locked),
        }
        s1, s2 = st.columns(2)
        save_settings = s1.form_submit_button('Save', disabled = locked, use_container_width = True)
        reset_settings = s2.form_submit_button('Reset', disabled = locked, use_container_width = True)
    if save_settings and not locked:
        for k, v in new_values.items():
            PS.set(k, v)
        st.success('Settings saved')
    if reset_settings and not locked:
        PS.reset()
        st.rerun()


# Main tabs: choosing a saved site from the list or draw a new site
st.session_state['usage_history'] = job_history()
tab_pick, tab_draw, use_history = st.tabs(['Pick a site', 'Draw a new site', 'Usage history'])
with tab_pick:
    sites = all_sites()
    key = st.selectbox('Site', list(sites), format_func = lambda k: f'{k[0]} / {k[1]}') # select the site
    if st.button('Use this site'):
        st.session_state.pop('rows', None) # If use new site, session state (storing probably a past site) gets cleared
        st.session_state.pop('job_started', None)
        st.session_state['site'] = sites[key]
        st.rerun() # re-render the sidebar so the settings lock matches the new site

with tab_draw:
    m = folium.Map(location = [10, 106], zoom_start = 5) # Location of SE Asia
    Draw(draw_options = {'rectangle': True, 'polygon': False, 'polyline': False,
                          'circle': False, 'marker': False, 'circlemarker': False}).add_to(m)
    out = st_folium(m, height = 450, use_container_width = True, returned_objects = ['last_active_drawing'], key = 'draw_map') 
    # Reading the shape drawn
    drawing = out['last_active_drawing']
    if not drawing:
        st.info('Please draw a rectangle on the map')
    else:
        coords = out['last_active_drawing']['geometry']['coordinates'][0]
        W = min([x[0] for x in coords])
        E = max([x[0] for x in coords])
        S = min([x[1] for x in coords])
        N = max([x[1] for x in coords])
        country = st.text_input('Type the country name of the site')
        name = st.text_input('Type the name of the site')

        area = bbox_area(E, W, N, S)
        tile_km2 = PS.get_tile_km2()
        st.caption(f'Site with coordinates [{W}, {E}, {N}, {S}] has bbox area {area:.2f} km2, will {'' if area > tile_km2 else 'not'} be cut when exporting')
        if not (country and name):
            st.info('Enter a country and a name')
        else:
            try:
                site = site_from_bbox(E, W, N, S, country, name)
                if st.button('Save this site'):
                    st.session_state.pop('rows', None)
                    st.session_state.pop('job_started', None)
                    save_new_region(site, overwrite = False)
                    ok = True
                    st.session_state['site'] = site # Save the drawn site on session state
                    if ok: st.rerun()
            except Exception as e:
                st.error(f'Error: {type(e).__name__}, message: {str(e)[:200]}')

with use_history:
    st.info(f'Uses of this software so far: {len(st.session_state['usage_history'])} sites')
    st.dataframe(st.session_state['usage_history'])

if 'site' in st.session_state:
    s = st.session_state['site']
    st.success(f"Selected: {s.country} / {s.name}, tile_km2 = {s.tile_km2}")   


# The run pipeline
if 'site' not in st.session_state:
    st.info('Please pick or draw a site first')
else:
    job = Job.load_job(st.session_state['site'])
    if not job: 
        st.caption('Job has not been started')
    band_options, mask_options = Config.get_band_options(), Config.get_mask_options()
    bands = st.multiselect('Satellite bands', band_options,
                           default = job.band_types if job else ['Sentinel-2', 'Sentinel-1'])
    canopy_year = Config.get_canopy_year()
    if Config.get_canopy_band() in bands: # the canopy height map exists for one year only
        year_options = [canopy_year]
        st.caption(f'Canopy height is only available for {canopy_year}, so only {canopy_year} can be exported with it.')
    else:
        year_options = Config.get_years()
    years = st.multiselect('Years', year_options, default = year_options)
    mask_type = st.selectbox('GEDI mask', mask_options,
                             index = mask_options.index(job.mask_type) if job and job.mask_type in mask_options else 0) # Defaults to the user selection on reruns
    delete_local = st.checkbox('Delete local S1-S2 files after uploaded (recommended)', value = False)
    c1, c2, c3 = st.columns(3)
    with c1:
        start = st.button('Start exports', use_container_width = True)
    with c2:
        refresh = st.button('Refresh status', disabled = job is None, use_container_width = True)
    with c3:
        finish = st.button('Download & upload', disabled = job is None, use_container_width = True)

    if start:
        if not st.session_state['ee_ok']:
            st.info('Please sign in to Earth Engine first')
        elif not bands:
            st.info('Please choose at least one satellite band')
        elif not years:
            st.info('Please choose at least one year')
        else:
            with st.spinner('Starting exports...'):
                try: 
                    st.session_state.pop('rows', None)
                    st.session_state['job_started'] = True # locks the settings in the sidebar
                    start_job(st.session_state['site'], years, bands, mask_type, delete_local)
                    ok = True
                except Exception as e:
                    st.error(f'An error happened while starting exports, error type {type(e).__name__}, message: {str(e)[:200]}')
                    ok = False
                if ok:
                    st.rerun()

    if refresh:
        if not st.session_state['ee_ok']:
            st.info('Please sign in to Earth Engine first')
        else:
            with st.spinner('Exports on the way...'):
                try: 
                    st.session_state['rows'] = refresh_job(job)# Updates the rows whenever we refresh the site
                    ok = True
                except Exception as e:
                    st.error(f'An error happened while refreshing exports, error type {type(e).__name__}, message: {str(e)[:200]}')
                    ok = False
                if ok:
                    st.rerun()

    if finish:
        if not st.session_state['ee_ok'] or not get_hf_token():
            st.info('Please sign in to Earth Engine and/or setting a valid Hugging Face token first')
        else:
            with st.status('Downloading, matching shots, uploading...'):
                try:
                    st.session_state.pop('rows', None)
                    refresh_job(job)
                    finish_job(job, get_drive(), get_hf(), get_hf_repo_id())
                    ok = True
                except Exception as e:
                    st.error(f'An error happened while finishing exports, error type {type(e).__name__}, message: {str(e)[:200]}')
                    ok = False
                if ok: 
                    st.rerun()

    if 'rows' in st.session_state:
        st.dataframe(st.session_state['rows'], use_container_width=True)
    elif job:
        st.dataframe([{'name': k, **t} for k, t in job.tasks.items()], use_container_width=True)

        


