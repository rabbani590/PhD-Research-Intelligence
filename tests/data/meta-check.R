# Real data sets from published meta-analyses (R package metadat), analysed with metafor. Called by scripts/meta_check.py
out_dir<-paste0(commandArgs(TRUE)[1],"/")
suppressMessages({library(metafor);library(metadat)})
out<-list()
go<-function(name,m,d,...){
 if(m %in% c("OR","RR")) d<-d[!(d$events1==0&d$events2==0) & !(d$events1==d$n1&d$events2==d$n2),]
 e<-if(m %in% c("OR","RR","RD")) escalc(m,ai=d$events1,n1i=d$n1,ci=d$events2,n2i=d$n2) else if(m %in% c("MD","SMD")) escalc(m,m1i=d$m1,sd1i=d$sd1,n1i=d$n1,m2i=d$m2,sd2i=d$sd2,n2i=d$n2) else if(m=="ZCOR") escalc(m,ri=d$r,ni=d$n) else d

 write.csv(d,paste0(out_dir,name,".csv"),row.names=FALSE)
 for(meth in c("REML","DL")) for(hk in c(TRUE,FALSE)){ r<-rma(yi,vi,data=e,method=meth,test=if(hk)"knha" else "z",control=list(stepadj=.5,maxiter=10000,threshold=1e-14))
 out[[length(out)+1]]<<-data.frame(name=name,m=m,meth=meth,hk=hk,k=r$k,est=r$b[1],lb=r$ci.lb,ub=r$ci.ub,tau2=r$tau2,I2=r$I2,Q=r$QE)}}
d<-dat.bcg; go("bcg","RR",data.frame(study=paste(d$trial,d$author),events1=d$tpos,n1=d$tpos+d$tneg,events2=d$cpos,n2=d$cpos+d$cneg))
for(x in c("li2007","egger2001","nielweise2007","lee2004","linde2005")){d<-get(paste0("dat.",x));d<-d[complete.cases(d[c("ai","n1i","ci","n2i")]),];d<-data.frame(study=paste(seq_len(nrow(d)),d$study),events1=d$ai,n1=d$n1i,events2=d$ci,n2=d$n2i);for(m in c("OR","RR","RD")) go(paste0(x,"_",m),m,d)}
d<-dat.normand1999; dd<-data.frame(study=paste(d$study),m1=d$m1i,sd1=d$sd1i,n1=d$n1i,m2=d$m2i,sd2=d$sd2i,n2=d$n2i)
for(m in c("MD","SMD")) go(paste0("normand_",m),m,dd)
d<-dat.curtis1998; dd<-data.frame(study=paste(d$id),m1=d$m2i,sd1=d$sd2i,n1=d$n2i,m2=d$m1i,sd2=d$sd1i,n2=d$n1i); go("curtis_SMD","SMD",dd)
for(x in c("molloy2014","mcdaniel1994")){d<-get(paste0("dat.",x));go(paste0(x,"_COR"),"ZCOR",data.frame(study=paste(seq_len(nrow(d))),r=d$ri,n=d$ni))}
for(x in c("hackshaw1998","raudenbush1985","bangertdrowns2004")){d<-get(paste0("dat.",x));go(paste0(x,"_GEN"),"GEN",data.frame(study=paste(seq_len(nrow(d))),yi=as.numeric(d$yi),vi=as.numeric(d$vi)))}
write.csv(do.call(rbind,out),paste0(out_dir,"R.csv"),row.names=FALSE)
