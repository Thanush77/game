from fix import *
a0,a1=int(sys.argv[1]),int(sys.argv[2]); sm=shadowmask(); O='/tmp/shadow/weed/out/playback'; os.makedirs(O,exist_ok=True)
for n in [n for n in N if a0<=S[n]<=a1]:
    s=S[n]; don=[nameof(x) for x in ((462,465,459,468,s+6,s-6,s+3,s-3) if s>438 else (s+6,s+12,462,465,s+3,s-6,459,s-12)) if 354<=x<=471]; don=[d for d in dict.fromkeys(don) if d!=n]
    r,q,k,info=repair(n,don,sm); print(info,flush=True)
    if len(info)>1: cv2.imwrite(f'{O}/{n}.png',r,[cv2.IMWRITE_PNG_COMPRESSION,6]); np.savez_compressed(f'{O}/{n}.z.npz',q=q,k=k)
    drop({nameof(462),nameof(465),nameof(459)})
