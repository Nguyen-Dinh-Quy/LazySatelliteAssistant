""" Authenticate, logins, initializes Google Earth Engine, Google Drive, and HuggingFace. """
import os, re, json
from dotenv import load_dotenv, set_key, get_key, dotenv_values
import ee
import huggingface_hub as hf
from huggingface_hub.errors import HfHubHTTPError
from googleapiclient.errors import HttpError
from . import config as c
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build, Resource
from google.auth.exceptions import RefreshError


def init_ee(project: str, interactive: bool = False) -> None:

    project = project.strip() if project is not None else project
    if not project:
        raise ValueError('Empty project name')

    if not re.fullmatch(r'[a-z][a-z0-9-]{4,28}[a-z0-9]', project):
        raise ValueError(f'Project name {project} is invalid; cloud project ids use lowercase letters, digits and hyphens, 6–30 characters, starting with a letter; fix in .env')

    try:
        ee.Initialize(project = project)
        ee.Number(1).getInfo()
    except Exception as e:
        if isinstance(e, ee.EEException): # Either a login problem or a project one 
            if any(p in str(e).lower() for p in ['authorize', 'earthengine authenticate', 'invalid_grant']):
                if interactive:
                    ee.Authenticate(force = True, auth_mode = 'localhost')
                    ee.Initialize(project = project)
                else:
                    raise RuntimeError('Not signed in to Earth Engine; use Sign in / the login command') from e
            else:
                raise RuntimeError(f'Error found in project {project}: {str(e)}') from e
            
        elif isinstance(e, RefreshError): # A login problem, requires login again
            if not interactive: 
                raise RuntimeError('Not signed in to Earth Engine; use Sign in / the login command') from e
            else:
                ee.Authenticate(force = True, auth_mode = 'localhost')
                ee.Initialize(project = project)
        else: 
            raise 
        
    ee.Number(1).getInfo()


def get_project() -> (str | None):

    key = dotenv_values(c.Config.get_env_path()).get('EE_PROJECT')

    if key is None or not key.strip(): return None
    return key.strip()


def save_project(project: str, override: bool = True) -> None:
    """ Raise an error if cannot save the project if a RuntimeError occurs or override = False, passed 
     to interface functions that will display it on screen. Returns None if saved successfully. """

    check = get_project()
    if not project: raise ValueError('Project name is empty')
    if not override and check and check != project.strip(): # Refuses if not allowed to override existing key before EE calls, optimizing time.
        raise RuntimeError(f'Value {project} cannot overwrite an existing project {check} unless override is allowed')
    try:
        init_ee(project = project) 

    except RuntimeError as e:
        raise RuntimeError(f'An error occurred while trying to save the project: {str(e)}') from e

    except ValueError as e:
        raise ValueError(f'An error occured while trying to save the project: {str(e)}') from e

    set_key(c.Config.get_env_path(), key_to_set = 'EE_PROJECT', value_to_set = project.strip())


def drive_service() -> Resource:

    try:
        cre_args = ee.oauth.get_credentials_arguments()
    except FileNotFoundError as e:
        raise RuntimeError('Not signed in to Earth Engine; use Sign in / the login command') from e
    except json.JSONDecodeError as e:
        raise RuntimeError('Earth Engine login file is corrupt; sign in again') from e
    
    credentials = Credentials(None, **cre_args)
    client = build('drive', 'v3', credentials = credentials, cache_discovery = False)

    try:
        client.files().list(pageSize = 3).execute()
    except (HttpError, RefreshError) as e:
        raise RuntimeError(f'An error occurred: {str(e)}') from e
    return client


def hf_api() -> hf.HfApi:

    hf_token = get_hf_token()
    if hf_token is None: 
        raise ValueError('No Hugging Face token; enter it in the app or add HF_TOKEN to .env')

    try:
        hf.HfApi(token = hf_token).whoami()
    except HfHubHTTPError as e:
        raise ValueError('Invalid Hugging Face token') from e

    return hf.HfApi(token = hf_token)

def get_hf_token() -> (str | None):

    token = dotenv_values(c.Config.get_env_path()).get('HF_TOKEN')
    if token is None or not token.strip():
        return None

    return token.strip()


def save_hf_token(token: str) -> None:

    if token is None or not token.strip():
        raise ValueError('No Hugging Face token; enter it in the app or add HF_TOKEN to .env')
    try:
        hf.HfApi(token = token).whoami()
    except HfHubHTTPError as e:
        raise ValueError('Invalid Hugging Face token') from e

    set_key(c.Config.get_env_path(), 'HF_TOKEN', token.strip())

def get_hf_repo_id() -> str:
    """The user's dataset repo from .env, or the Config default."""
    repo_id = dotenv_values(c.Config.get_env_path()).get('HF_REPO_ID')
    return repo_id.strip() if repo_id and repo_id.strip() else c.Config.get_hf_repo_id()


def hf_owns_repo(api: hf.HfApi, repo_id: str) -> bool:
    """True if the token's user (or one of their organisations) owns the repo's namespace."""
    me = api.whoami()
    owners = {me['name']} | {o['name'] for o in me.get('orgs', [])}
    return repo_id.split('/')[0] in owners


def save_hf_repo_id(repo_id: str, api: hf.HfApi) -> None:
    repo_id = (repo_id or '').strip()
    if repo_id.count('/') != 1 or not all(repo_id.split('/')):
        raise ValueError("Repo ID must look like 'username/repo-name'")
    if hf_owns_repo(api, repo_id):
        # the user's own namespace: create the dataset repo if it doesn't exist yet
        api.create_repo(repo_id, repo_type = 'dataset', private = True, exist_ok = True)
    else:
        try:
            api.repo_info(repo_id, repo_type = 'dataset')   # someone else's repo must already exist
        except HfHubHTTPError as e:
            raise ValueError(f'Dataset repo {repo_id} not found or not visible with this token') from e
    set_key(c.Config.get_env_path(), 'HF_REPO_ID', repo_id)

    