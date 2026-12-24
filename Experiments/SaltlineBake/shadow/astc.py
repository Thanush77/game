import numpy as np,subprocess,os,mmap
def read(f):
    t='/dev/shm/%d.raw'%os.getpid(); subprocess.run(['/tmp/shadow/dec',f,t],check=True); b=np.fromfile(t,np.uint8); os.remove(t); w,h=np.frombuffer(b[:8].tobytes(),np.int32); return b[8:].reshape(h,w,4)[...,[2,1,0,3]]      # BGRA
