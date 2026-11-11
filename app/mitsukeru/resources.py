"""Machine-aware resource choices; no default wall-clock or per-job memory cap.

Available memory is an estimate, not an allocation guarantee. Linux cgroup
limits and CPU affinity narrow host capacity. Explicit request caps are optional.
"""
import math,os,pathlib,time,zipfile
import psutil

THREAD_ENV=('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
RESERVE_FRACTION=.10
CRITICAL_FRACTION=.02

class ResourceUnavailable(MemoryError):pass

def optional_caps(request):
    result={}
    for key in ('budget_minutes','memory_mb','threads'):
        value=request.get(key)
        if value is not None and (type(value) is not int or value<=0):
            raise ValueError(key+' must be a positive integer when an administrator supplies it')
        result[key]=value
    return result

def _read(path):
    try:return pathlib.Path(path).read_text(encoding='utf-8').strip()
    except (OSError,UnicodeError):return None

def _positive(value):
    try:
        number=int(value)
        return number if 0<number<2**60 else None
    except (TypeError,ValueError):return None

def _cpu_set(value):
    if not value:return None
    result=set()
    try:
        for part in value.split(','):
            bounds=part.split('-');start=int(bounds[0]);end=int(bounds[-1])
            if start<0 or end<start or end-start>100000:return None
            result.update(range(start,end+1))
    except ValueError:return None
    return result or None

def cgroup_constraints(proc_root=pathlib.Path('/proc')):
    """Resolve this process's mounts and all visible limiting ancestors (v1/v2)."""
    memberships=_read(pathlib.Path(proc_root)/'self/cgroup')
    mounts=_read(pathlib.Path(proc_root)/'self/mountinfo')
    if not memberships or not mounts:return {}
    groups={}
    for line in memberships.splitlines():
        pieces=line.split(':',2)
        if len(pieces)!=3:continue
        for controller in pieces[1].split(','):groups[controller]=pieces[2]
    cpu_limits=[];memory_limits=[];headrooms=[];cpus=None
    for line in mounts.splitlines():
        try:left,right=line.split(' - ',1);fields=left.split();fs,device,options=right.split()[:3]
        except ValueError:continue
        if fs not in ('cgroup','cgroup2') or len(fields)<5:continue
        unescape=lambda s:s.replace('\\040',' ').replace('\\011','\t').replace('\\134','\\')
        mount=pathlib.Path(unescape(fields[4]));mount_origin=unescape(fields[3])
        controllers=[''] if fs=='cgroup2' else [c for c in ('cpu','memory','cpuset') if c in options.split(',')]
        for controller in controllers:
            group=groups.get(controller)
            if group is None:continue
            if mount_origin=='/':relative=group.lstrip('/')
            elif group==mount_origin:relative=''
            elif group.startswith(mount_origin.rstrip('/')+'/'):relative=group[len(mount_origin):].lstrip('/')
            elif group=='/':relative='' # cgroup namespace rooted at the mount
            else:continue
            current=mount/relative
            if '..' in pathlib.PurePosixPath(relative).parts:continue
            while True:
                if fs=='cgroup2' or controller=='cpu':
                    quota=_read(current/'cpu.max') if fs=='cgroup2' else None
                    if quota:
                        values=quota.split();q=_positive(values[0]);period=_positive(values[1]) if len(values)>1 else None
                    else:q=_positive(_read(current/'cpu.cfs_quota_us'));period=_positive(_read(current/'cpu.cfs_period_us'))
                    if q and period:cpu_limits.append(q/period)
                if fs=='cgroup2' or controller=='memory':
                    limit=_positive(_read(current/('memory.max' if fs=='cgroup2' else 'memory.limit_in_bytes')))
                    usage=_read(current/('memory.current' if fs=='cgroup2' else 'memory.usage_in_bytes'))
                    if limit:
                        memory_limits.append(limit)
                        try:headrooms.append(max(0,limit-int(usage)))
                        except (TypeError,ValueError):pass
                if fs=='cgroup2' or controller=='cpuset':
                    available=_cpu_set(_read(current/'cpuset.cpus.effective') or _read(current/'cpuset.cpus'))
                    if available:cpus=available if cpus is None else cpus&available
                if current==mount:break
                parent=current.parent
                if parent==current or not parent.is_relative_to(mount):break
                current=parent
    return {'cpu_quota':min(cpu_limits) if cpu_limits else None,'cpuset':sorted(cpus) if cpus else None,
            'memory_limit_bytes':min(memory_limits) if memory_limits else None,
            'memory_available_bytes':min(headrooms) if headrooms else None}

def machine_snapshot():
    vm=psutil.virtual_memory();host_count=psutil.cpu_count() or os.cpu_count() or 1
    try:affinity=psutil.Process().cpu_affinity()
    except (AttributeError,NotImplementedError,psutil.Error):
        try:affinity=sorted(os.sched_getaffinity(0))
        except (AttributeError,OSError):affinity=list(range(host_count))
    limits=cgroup_constraints() if os.name=='posix' else {}
    cpus=set(affinity)
    if limits.get('cpuset'):cpus&=set(limits['cpuset'])
    usable=max(1,len(cpus))
    if limits.get('cpu_quota'):usable=min(usable,max(1,math.ceil(limits['cpu_quota'])))
    total=min(vm.total,limits.get('memory_limit_bytes') or vm.total)
    available=min(vm.available,limits['memory_available_bytes']) if limits.get('memory_available_bytes') is not None else vm.available
    available=max(0,min(total,available));reserve=int(total*RESERVE_FRACTION)
    return {'host_logical_cpus':host_count,'affinity_cpus':sorted(cpus),'usable_cpu_threads':usable,
            'cpu_quota':limits.get('cpu_quota'),'memory_total_bytes':total,'memory_available_bytes':available,
            'memory_reserve_bytes':reserve,'additional_memory_headroom_bytes':max(0,available-reserve),
            'critical_memory_pressure':available<total*CRITICAL_FRACTION,'cgroup_limits':limits}

def estimate_working_bytes(artifacts,root):
    """Approximate array+working-copy footprint, not a promise of peak memory."""
    total=0
    for artifact in artifacts:
        if artifact.get('kind')!='model':continue
        path=pathlib.Path(root)/artifact['path']
        try:
            with zipfile.ZipFile(path) as archive:total+=sum(i.file_size for i in archive.infolist())*2
        except (OSError,zipfile.BadZipFile):total+=path.stat().st_size*2
    return total

def resource_plan(caps=None,estimated_bytes=0,snapshot=None):
    caps=optional_caps(caps or {});machine=snapshot if snapshot is not None else machine_snapshot()
    threads=min(machine['usable_cpu_threads'],caps['threads']) if caps['threads'] else machine['usable_cpu_threads']
    return {'mode':'adaptive','admin_caps':caps,'threads':max(1,threads),'machine':machine,
            'estimated_working_bytes':estimated_bytes,'estimate_scope':'Approximate model array and working-copy footprint; not a peak-memory guarantee',
            'default_deadline_seconds':None,'memory_policy':'Available host/cgroup headroom; cooperative batch sizing; sustained critical pressure protection'}

def environment(plan):return {key:str(plan['threads']) for key in THREAD_ENV}

def deadline_seconds(spec):
    value=spec.get('budget_minutes')
    return value*60 if value is not None else None

def memory_stop_reason(spec,rss,snapshot):
    cap=spec.get('memory_mb')
    if cap is not None and rss>cap*1024**2:return 'memory_exceeded'
    # A live-pressure safeguard, not a fixed maximum job size. The supervisor
    # requires sustained pressure before using this reason to stop a process.
    if snapshot['critical_memory_pressure'] and rss>snapshot['memory_available_bytes']:return 'memory_pressure'
    return None

def batch_size(bytes_per_item,remaining,snapshot=None):
    if type(bytes_per_item) is not int or bytes_per_item<=0 or type(remaining) is not int or remaining<0:raise ValueError('Invalid batch memory estimate')
    if not remaining:return 0
    available=(snapshot or machine_snapshot())['additional_memory_headroom_bytes']
    if bytes_per_item>available:raise ResourceUnavailable('One work item exceeds currently available memory headroom; reduce the operation or free memory')
    return min(remaining,max(1,available//bytes_per_item))

_current=None
class ResourceRuntime:
    """Worker checkpoints refresh native thread pools and allocation estimates."""
    def __init__(self,plan=None):
        self.caps=(plan or {}).get('admin_caps',{});self.plan=plan or resource_plan();self.last_check=-float('inf');self.controller=None;self.previous=None
    def __enter__(self):
        global _current
        self.previous=_current;_current=self;self.checkpoint(force=True);return self
    def checkpoint(self,required_bytes=0,force=False):
        if not force and not required_bytes and time.monotonic()-self.last_check<.5:return self.plan
        self.plan=resource_plan(self.caps);self.last_check=time.monotonic()
        if required_bytes>self.plan['machine']['additional_memory_headroom_bytes']:raise ResourceUnavailable('The requested allocation exceeds current memory headroom; this operation cannot fit at present')
        os.environ.update(environment(self.plan))
        try:
            from threadpoolctl import threadpool_limits
            if self.controller is not None:self.controller.restore_original_limits()
            self.controller=threadpool_limits(limits=self.plan['threads'])
        except ImportError:self.controller=None
        return self.plan
    def __exit__(self,*args):
        global _current
        if self.controller is not None:self.controller.restore_original_limits()
        _current=self.previous

def checkpoint(required_bytes=0):
    if _current:return _current.checkpoint(required_bytes)
    plan=resource_plan()
    if required_bytes>plan['machine']['additional_memory_headroom_bytes']:raise ResourceUnavailable('Allocation exceeds available memory headroom')
    return plan
