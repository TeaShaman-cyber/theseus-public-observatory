(* Wolfram Language evaluator: exact algebra, independent of Python. *)
Module[{t,al},
 t={-a u-1,-1,a v-1};
 al=FullSimplify[{-3 t[[1]]+4 t[[2]]-t[[3]],t[[3]]-t[[1]],3 t[[3]]-4 t[[2]]+t[[1]]}/(2 a),a>0];
 <|"Alpha"->al,
 "WidthIdentity"->FullSimplify[Max@@al-Min@@al==2 Abs[u-v],Element[{u,v},Reals]&&a>0],
 "FilterResponses"->Expand[{{1,1,-2},{1,-2,1}}.{b,b+m,b+2m}/4],
 "CumulantContrast"->Series[((c1 q+c2 q^2/2+c3 q^3/6+c4 q^4/24)/q /. q->-a)-((c1 q+c2 q^2/2+c3 q^3/6+c4 q^4/24)/q /. q->a),{a,0,3}]|>]
Module[{p=7/10,r=3/10,z,h,a=1/2},
 z[q_]:=-Log[(p^q+r^q)/2]/Log[2]; h[q_]:=z[q]/q;
 <|"ExactContrast"->FullSimplify[h[-a]-h[a]],
 "NumericContrast"->N[h[-a]-h[a],25],
 "LocalCumulant"->FullSimplify[-D[z[q],{q,2}]/2 /. q->0],
 "LocalNumeric"->N[-D[z[q],{q,2}]/2 /. q->0,25]|>]
