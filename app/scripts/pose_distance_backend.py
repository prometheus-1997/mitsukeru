"""Optional double-precision OpenCL atom distances with a measured CPU fallback."""
import importlib
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np


def cpu_distances(receptor, ligand):
    return np.linalg.norm(receptor[:,None,:]-ligand[None,:,:],axis=2)


class OpenCLDistances:
    def __init__(self):
        os.environ.setdefault("PYOPENCL_NO_CACHE","1")
        optional=Path(os.environ.get("MITSUKERU_OPENCL_PATH",
            Path(__file__).resolve().parents[1]/"deployment/docking/opencl"))
        if optional.is_dir() and str(optional) not in sys.path:
            sys.path.insert(0,str(optional))
        cl=importlib.import_module("pyopencl")
        devices=[]
        for platform in cl.get_platforms():
            try:
                devices.extend(d for d in platform.get_devices(device_type=cl.device_type.GPU) if d.double_fp_config)
            except cl.LogicError:
                continue
        if not devices:
            raise RuntimeError("No double-precision OpenCL GPU")
        self.device=max(devices,key=lambda d:d.max_compute_units)
        self.context=cl.Context([self.device])
        self.queue=cl.CommandQueue(self.context)
        self.cl=cl
        kernel="""
        #pragma OPENCL EXTENSION cl_khr_fp64 : enable
        #pragma OPENCL FP_CONTRACT OFF
        __kernel void distances(__global const double *r, __global const double *l,
                                int width, __global double *output) {
            const size_t k=get_global_id(0);
            const size_t i=3*(k/width),j=3*(k%width);
            const double a=r[i]-l[j],b=r[i+1]-l[j+1],c=r[i+2]-l[j+2];
            output[k]=sqrt((a*a+b*b)+c*c);
        }
        """
        self.program=cl.Program(self.context,kernel).build()
        self.kernel=cl.Kernel(self.program,"distances")

    def __call__(self,receptor,ligand):
        cl=self.cl
        a=np.ascontiguousarray(receptor,dtype=np.float64)
        b=np.ascontiguousarray(ligand,dtype=np.float64)
        out=np.empty((len(a),len(b)),dtype=np.float64)
        if max(a.nbytes,b.nbytes,out.nbytes)>self.device.max_mem_alloc_size:
            raise MemoryError("OpenCL block exceeds the device allocation limit")
        flags=cl.mem_flags
        x=cl.Buffer(self.context,flags.READ_ONLY|flags.COPY_HOST_PTR,hostbuf=a)
        y=cl.Buffer(self.context,flags.READ_ONLY|flags.COPY_HOST_PTR,hostbuf=b)
        z=cl.Buffer(self.context,flags.WRITE_ONLY,out.nbytes)
        self.kernel(self.queue,(out.size,),None,x,y,np.int32(len(b)),z)
        cl.enqueue_copy(self.queue,out,z).wait()
        return out


def choose_distance_backend(receptor,ligand,remaining_blocks):
    report={"backend":"numpy","device":None}
    if len(receptor)*len(ligand)<4096:
        return cpu_distances,report
    try:
        t=perf_counter()
        gpu=OpenCLDistances()
        warm=gpu(receptor,ligand)
        startup=perf_counter()-t
        expected=cpu_distances(receptor,ligand)
        if not np.allclose(warm,expected,rtol=0,atol=1e-12):
            raise ValueError("GPU distance mismatch")
        def measure(fn):
            start=perf_counter()
            for _ in range(3):
                fn(receptor,ligand)
            return (perf_counter()-start)/3
        cpu,gpu_time=measure(cpu_distances),measure(gpu)
        report.update({"device":gpu.device.name,"cpu_seconds_per_block":cpu,
                       "gpu_seconds_per_block":gpu_time,"gpu_startup_seconds":startup})
        if startup+gpu_time*remaining_blocks>=cpu*remaining_blocks:
            return cpu_distances,report
    except Exception as error:
        report["accelerator_unavailable"]=type(error).__name__
        return cpu_distances,report

    def compute(a,b):
        try:
            return gpu(a,b)
        except Exception:
            report["cpu_fallback"]=True
            return cpu_distances(a,b)
    report["backend"]="opencl-fp64"
    return compute,report

