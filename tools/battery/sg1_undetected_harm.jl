# 8.205 follow-up: when the harmed 10% is not found, is it cleared as useful? julia --project=sim tools/battery/sg1_undetected_harm.jl
using BenefutureSim, Random, Statistics
include(joinpath(@__DIR__, "..", "..", "sim", "test", "sg1_worlds.jl"))
for n in (400,1000,2000,4000)
  miss=0; hu=0; codes=Dict{Int,Int}(); hu_all=0
  for s in 3001:3300
    rng=det_rng(s,:m4); grp=rand(rng,n); A=grp .<0.3; B=(grp .>=0.3).&(grp .<0.4)
    T=sg1_traits(rng,n,8;sub=0.3,base=A); T[:,1]=A; T[:,2]=B
    y=1.0 .*A .-0.5 .*B .+1.5 .*randn(rng,n)
    pe=subgroup_peel(y,T;z=2.0); G=maximum(pe.labels)+1
    v=group_verdict(y,pe.labels,G;harm_boundary=0.1,z=2.0,min_records=20)
    c=[Int(v[l+1].code) for l in pe.labels[B]]
    cleared=mean(c.==1); refused=mean(c.==-1)
    if refused<0.5; miss+=1; k=argmax(x->count(==(x),c),unique(c)); codes[k]=get(codes,k,0)+1; end
    hu+= cleared>0.5
  end
  println("n=$n harmed mostly not refused: $miss/300, their code then: $codes; harmed mostly cleared as useful: $hu/300 ", proportion_interval(hu,300))
end
