
""" Builds a pipeline for jobs"""
from __future__ import annotations
from dataclasses import dataclass, field
from .config import Config
from .regions import Site
from .naming import job_file, dataset_name, dataset_folder, dataset_dir
from .datasets import cut_region, pieces_from_meta, describe, mangrove_ok, gedi_pixel_counts, wetland_ok, upland_tropical_ok
from .exports import latest_operations, export_to_drive, export_status, find_folder, drive_files, delete_file, download
from googleapiclient.discovery import Resource
from .hfpush import push_to_hf
from .shots import shot_number_files
from huggingface_hub import HfApi
from huggingface_hub.errors import HfHubHTTPError
from googleapiclient.errors import HttpError
from google.auth.exceptions import RefreshError
import ee, os
import json, pandas as pd
from datetime import datetime
from pathlib import Path

@dataclass
class Job:
    site: Site
    years: list[int]
    regions: list[Site] # [site] if is small Site, list of piece names otherwise
    tasks: dict[str, dict]
    delete_local: bool
    mask_type: str = 'Mangrove' # job files saved before these fields existed were mangrove S1 + S2 jobs
    band_types: list[str] = field(default_factory = lambda: ['Sentinel-2', 'Sentinel-1'])
    start_time: str | None = None
    end_time: str | None = None

    def save(self):
        target_dir = job_file(self.site)
        target_dir.parent.mkdir(parents = True, exist_ok = True)
        with open(target_dir, 'w', encoding = 'utf-8') as f:
            json.dump(self.to_dict(), f, indent = 2)

    def to_dict(self):
        regs = [s.to_dict() for s in self.regions]
        return {'site' : self.site.to_dict(), 'years' : self.years,
                'regions' : regs, 'tasks' : self.tasks,
                'delete_local' : self.delete_local, 'mask_type' : self.mask_type,
                'band_types' : self.band_types, 'start_time': self.start_time, 'end_time': self.end_time}

    @classmethod
    def load_job(cls, site: Site) -> Job | None:

        target_dir = job_file(site)
        if not target_dir.exists():
            return None
        return cls.load_file(target_dir)

    @classmethod
    def load_file(cls, path: Path) -> Job:

        with open(path, encoding = 'utf-8') as f:
            data = json.load(f)
            data['site'] = Site(**data['site'])
            regs, rep = data['regions'], []
            for s in regs:
                rep.append(Site(**s))
            data['regions'] = sorted(rep, key = lambda x: x.name)
            return Job(**data)


def build_mask(mask_type: str, gedi_proj: ee.Projection) -> ee.Image:
    if mask_type == 'Mangrove':
        return mangrove_ok(gedi_proj)
    if mask_type == 'Wetland':
        return wetland_ok(gedi_proj)
    if mask_type == 'Upland Tropical':
        return upland_tropical_ok(gedi_proj)
    raise ValueError(f'unknown mask type {mask_type}')


def start_job(site: Site, years: list[int], list_sats: list[str], mask_type: str, delete_local: bool = False) -> Job:
    '''Responsible for handling the job until its files are exported successfully to Drive.'''
    start_time = datetime.now().isoformat() # text, so it can be saved as JSON
    list_sats = [s for s in Config.get_band_options() if s in list_sats] # fixed band order, whatever order they were picked in
    canopy_band, canopy_year = Config.get_canopy_band(), Config.get_canopy_year()
    if canopy_band in list_sats and set(years) != {canopy_year}:
        raise ValueError(f'{canopy_band} is only available for {canopy_year}; choose only that year')
    job = Job.load_job(site)
    if job is None or job.mask_type != mask_type: # which pieces are kept depends on the mask
        if job is None:
            job = Job(site = site, years = years, tasks = {}, delete_local = delete_local, regions = [])
        job.regions = [site]
        if site.tile_km2 is not None:
            job.regions = sorted(pieces_from_meta(cut_region(site, mask_type), site), key = lambda x: x.name)
    job.years = sorted(set(job.years) | set(years))
    job.delete_local = delete_local
    job.mask_type = mask_type
    job.band_types = list_sats
    if job.start_time is None: job.start_time = start_time # a restart keeps the first start time
    job.save()

    running = latest_operations()
    running = {k: v for k, v in running.items() if v['metadata'].get('state') in ['PENDING', 'RUNNING']}

    for region in job.regions:
        try:
            info = describe(region)
            mask_ok = build_mask(job.mask_type, info.gedi_proj)
            counts = gedi_pixel_counts(info, mask_ok)
        except Exception as e:
            for y in years:
                key = dataset_name(region, y, job.band_types, job.mask_type)[:100]
                job.tasks[key] = {'region': region.name, 'country': region.country, 'year': y,
                                  'task_id': None, 'stage': f'failed, error type {type(e).__name__}, error message: {str(e)[:300]}'}
            job.save()
            continue
        for y in years:
            key = dataset_name(region, y, job.band_types, job.mask_type)[:100]
            try:
                if key in job.tasks and job.tasks[key]['stage'] in ['exported', 'downloaded', 'shots_done', 'pushed', 'cleaned']:
                    continue
                status, task_id = export_to_drive(info, mask_ok, y, counts[str(y)], running, job.band_types, job.mask_type) # The progress check happens
                if status in ('started', 'running'):
                    if key in job.tasks and task_id is None: # i.e. when the task exists
                        job.tasks[key]['stage'] = status # Keep the existing task_id intact
                    else:
                        job.tasks[key] = {'region': region.name, 'country': region.country, 'year': y,
                                          'task_id': task_id, 'stage': status}
                else:
                    job.tasks[key] = {'region': region.name, 'country': region.country, 'year': y,
                                      'task_id': None, 'stage': None}
                    if status in ('too_big', 'bad_bands'):
                        job.tasks[key]['stage'] = f'failed: {status}'
                    elif status == 'exists':
                        job.tasks[key]['stage'] = 'downloaded'
                    elif status == 'no_gedi':
                        job.tasks[key]['stage'] = f'no_gedi'
                    else:
                        raise ValueError(f'unknown status {status}')
                job.save()
            except Exception as e:
                job.tasks[key] = {'region': region.name, 'country': region.country, 'year': y,
                                  'task_id': None, 'stage': f'failed, error type {type(e).__name__}, error message: {str(e)[:300]}'}
                job.save()

    job.save()
    return job

def refresh_job(job: Job) -> list[dict]:
    '''Check if the job succeeds to update the stage to exported. Checks for started or running tasks, then look
    up on EE whether their statuses are updated to a new stage'''

    tasks = job.tasks
    names = [k for k, v in tasks.items() if tasks[k]['stage'] in ('started', 'running')]
    e_status = export_status(names = names)
    for k1, v1 in e_status.items():
        if v1['state'] == 'SUCCEEDED':
            tasks[k1]['stage'] = 'exported'
            job.save()
        if v1['state'] in ('FAILED', 'CANCELLED'):
            tasks[k1]['stage'] = f'failed, Earth Engine refuses the task with message: {v1['fail_reason']}'
            job.save()
        # else: do not update
    job.save()
    return [{'name': k, **t, **e_status.get(k, {})} for k, t in job.tasks.items()]

def finish_job(job: Job, service: Resource, api: HfApi, repo_id: str):
    """Finish the job by pushing exported tasks to Hugging Face."""
    tasks = job.tasks

    for region in job.regions:
        try:
            reg_dir = dataset_dir(region, job.band_types, job.mask_type)
            info = describe(region)
            mask_ok = build_mask(job.mask_type, info.gedi_proj)
            folder_id = find_folder(service = service, name = dataset_folder(region, job.band_types, job.mask_type))
            drive = drive_files(service = service, folder_id = folder_id) if folder_id else []
        except Exception as e:
            for k, task in job.tasks.items():
                if task['region'] == region.name and task['country'] == region.country:
                    task['stage'] = f'failed, error type {type(e).__name__}, error message: {str(e)[:300]}'
            job.save()
            continue
        for y in job.years:
            key = dataset_name(region, y, job.band_types, job.mask_type)
            if key[:100] not in tasks: continue
            task = tasks[key[:100]]
            try:
                to_download = [f for f in drive if f['name'] == f'{key}.tif' or (f['name'].startswith(f'{key}-') and f['name'].endswith('.tif'))]
                if task['stage'] == 'exported':
                    if not to_download:
                        task['stage'] = 'failed, no such files found in Drive'
                        job.save()
                        continue
                    for f in to_download:
                        download(service = service, file = f, dest_dir = reg_dir)
                    task['stage'] = 'downloaded'
                    job.save()
                if task['stage'] == 'downloaded':                      
                    status, row = shot_number_files(info, mask_ok, y, job.band_types, job.mask_type)
                    if not (status == 'exists' or (status == 'done' and row['match'])): 
                        task['stage'] = 'failed, shot_number row either not found or does not match'
                        job.save()
                        continue
                    task['stage'] = 'shots_done'
                    job.save()
                if task['stage'] == 'shots_done':
                    push_to_hf(region, api, repo_id, job.band_types, job.mask_type, [y])
                    task['stage'] = 'pushed'
                    job.save()
                if task['stage'] == 'pushed':
                    for f in to_download: 
                        delete_file(service, f, reg_dir if job.delete_local else None)
                    task['stage'] = 'cleaned'
                    job.save()
                task['end_time'] = datetime.now().isoformat()
                job.save()
            except (HttpError, RefreshError, ee.EEException, HfHubHTTPError, OSError,
                    RuntimeError, KeyError, ValueError, TypeError) as e:
                task['stage'] = f'failed, error type {type(e).__name__}, error message: {str(e)[:200]}'
                job.save()
                continue      
    job.end_time = datetime.now().isoformat()
    job.save()

def job_history() -> pd.DataFrame:
    folder_path = Path(os.path.join(Config.get_work_dir(), 'jobs'))
    tbdf = []
    for file in folder_path.rglob('*.json'):
        job = Job.load_file(file) # fills in defaults for fields that older job files don't have
        tbdf.append({'Country': job.site.country, 'Site name': job.site.name, 'Mask type': job.mask_type,
                     'Number of tasks': len(job.tasks), 'Band types': job.band_types, 'Delete local file choice': job.delete_local,
                     'Started at': job.start_time, 'Ended at': job.end_time})
    tbdf.sort(key = lambda x: (x['Country'], x['Site name']))
    df = pd.DataFrame(tbdf)
    df['No.'] = range(len(df))
    return df

                
                    
                    


                


