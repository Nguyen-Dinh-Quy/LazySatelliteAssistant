""" Exports pipeline to Drive from Earth Engine (proxy that later would be saved to local); software implementation of notebook step A,
Drive files are later saved to PC"""
from datetime import datetime, timezone
from .regions import Site
from .datasets import gedi_pixel_counts, file_dims, build_dataset
from .regioninfo import RegionInfo
from .naming import dataset_folder, dataset_name, dataset_dir
from .config import Config
from .settings import PersonalSettings as PS
from pathlib import Path
from googleapiclient.discovery import Resource
from googleapiclient.http import MediaIoBaseDownload
from googleapiclient.errors import HttpError
import ee


def export_to_drive(info: RegionInfo, mask_ok: ee.Image, y: int, count: int, running: set[str], list_sats: list[str],
                    mask_type: str) -> tuple[str, str | None]:
    """Export a Site to Drive.
    A Site of type piece should have been cut earlier by the pipeline before passed to this function."""

    # running = {op.get('metadata', {}).get('description') for op in ee.data.listOperations()
    #        if op.get('metadata', {}).get('state') in ('PENDING', 'RUNNING')}
    if count == 0:
        return 'no_gedi', None
    name = dataset_name(info.site, y, list_sats, mask_type)
    if any(dataset_dir(info.site, list_sats, mask_type).glob(f'{name}*.tif')):
        return 'exists', None
    if name[:100] in running:
        return 'running', None
    max_site_km2 = PS.get_max_site_km2()
    if info.area_km2 > max_site_km2 and not Config.get_allow_big_exports():
        return 'too_big', None
    img = build_dataset(info, mask_ok, y, list_sats)
    bands = img.bandNames().getInfo()    
    if bands != Config.get_expected_bands(list_sats):
        return 'bad_bands', None
    dims = file_dims(info, len(bands))
    export_args = dict(
        image=img.unmask(Config.get_nodata()), description=name[:100], folder=dataset_folder(info.site, list_sats, mask_type),
        fileNamePrefix=name, region=info.aoi, crs=info.crs, crsTransform=Config.get_export_transform(),
        maxPixels=1e13, fileFormat='GeoTIFF', formatOptions={'cloudOptimized': True, 'noData': Config.get_nodata()})
    if dims:                                   # region fits in one file: set the file box to its size
        export_args['fileDimensions'] = dims
    task = ee.batch.Export.image.toDrive(**export_args)
    task.start()
    return 'started', task.id


def latest_operations(names: list[str] | None = None) -> dict[str, dict]:

    latest = {}
    for op in ee.data.listOperations():
        md = op.get('metadata', {})
        d = md.get('description')
        if (names is None or d in names) and (d not in latest or md.get('createTime', '') > latest[d]['metadata'].get('createTime', '')):
            latest[d] = op

    return latest


def export_status(names: list[str]) -> dict[str, dict[str, object]]:
    """ Pipeline calls this function after every certain amount of time and updates to the display screen."""

    now = datetime.now(timezone.utc)
    latest = latest_operations(names)
    result = {}
    not_started = [t for t in names if t not in list(latest.keys())]
    for t in sorted(not_started):
        d_dict = {'state' : 'NOT_STARTED', '%' : None,
                  'used': None, 'start': None, 'end': None,
                  'minutes' : None, 'fail_reason': None}
        result[t] = d_dict


    for d in sorted(latest):
        d_dict = {}
        md = latest[d]['metadata']
        state, p = md.get('state'), md.get('progress', 0)
        d_dict['state'], d_dict['%'] = state, round(100 * p, 1)
        used = round(md.get('batchEecuUsageSeconds', 0) / 3600, 2)
        d_dict['used'] = used
        d_dict['start'], d_dict['end'], d_dict['minutes'], d_dict['fail_reason'] = None, None, None, None

        if state in ('RUNNING', 'SUCCEEDED') and md.get('startTime'):
            start = datetime.fromisoformat(md['startTime'].replace('Z', '+00:00'))
            end = datetime.fromisoformat(md['endTime'].replace('Z', '+00:00')) if md.get('endTime') else now
            d_dict['start'] = start.isoformat()
            if state == 'RUNNING':
                d_dict['minutes'] = round((now - start).total_seconds() / 60, 1)
            else:
                d_dict['end'] = end.isoformat()
                d_dict['minutes'] = round((end - start).total_seconds() / 60, 1)
            # line += f' {100 * p:5.1f}% | {(end - start).total_seconds() / 60:5.0f} min | {used:6.1f} EECU-h'
            # if state == 'RUNNING' and p > 0.05:
            #     line += f' -> ~{used / p:.0f} EECU-h total, ~{(now - start).total_seconds() / 60 / p:.0f} min total'
        elif state == 'FAILED':
            d_dict['fail_reason'] = latest[d].get('error', {}).get('message', '')

        result[d] = d_dict

    return result


# Drive --> PC functions

def find_folder(service: Resource, name: str) -> str | None:
    """ Finds the folder in Drive by name, returns its ID."""
    result = service.files().list(q=f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false",
                                  fields='files(id, name, modifiedTime)',).execute()['files']
    if not result:
        return None
    result.sort(key = lambda x: x['modifiedTime'], reverse = True)
    return result[0]['id']


def drive_files(service: Resource, folder_id: str) -> list[dict]:
    """Uses the folder ID returned by find_folder. Return a list of files,
    each being a dict of attributes for download()"""
    files = []
    token = None
    while True:
        result = service.files().list(q=f"'{folder_id}' in parents and trashed = false",
                                        fields='nextPageToken, files(id, name, size)',
                                        pageSize=1000,
                                        pageToken=token,).execute()
        files += result.get('files', [])
        token = result.get('nextPageToken')
        if token is None:
            break

    return files


def download(service: Resource, file: dict, dest_dir: Path) -> Path:

    dest_dir.mkdir(parents = True, exist_ok = True)
    target = dest_dir / file['name']
    part = target.with_name(target.name + '.part')
    if target.exists() and target.stat().st_size == int(file['size']):
        return target
    with open(part, 'wb') as f: # Temporary path, delete if size not matching
        request = service.files().get_media(fileId = file['id'])
        downloader = MediaIoBaseDownload(f, request, chunksize = 64 * 1024 * 1024) # Chunk size 64 MB
        done = False
        while not done:
            _, done = downloader.next_chunk() # Download takes place here

    downloaded_size = part.stat().st_size
    if downloaded_size != int(file['size']):
        part.unlink(missing_ok = True)
        raise RuntimeError(f'File {file['name']} does not match the size of the downloaded version: original Drive file size={int(file['size'])}, downloaded size={downloaded_size}, skipped this file')

    part.replace(target)
    return target


def delete_file(service: Resource, file: dict, local_dir: Path | None = None) -> None:
    """Delete a file on Drive after saving locally and push to Hugging Face,
      to free Drive base 15GB quota storage."""
    try:
        service.files().delete(fileId = file['id']).execute()
    except HttpError as e:
        if e.resp.status == 404:
            pass
        else:
            raise e
    if local_dir:
        target = local_dir / file['name']
        target.unlink(missing_ok = True)



    


 