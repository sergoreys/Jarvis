package ru.nexus.studio;
import java.io.*;
import java.util.*;
/** Small causal Transformer with frozen feature blocks and trainable output projection. */
public final class NativeModel {
 static final String ALPHABET="\n абвгдеёжзийклмнопрстуфхцчшщъыьэюяabcdefghijklmnopqrstuvwxyz0123456789.,!?-:;()";
 static final int D=32,H=4,K=2,S=8,C=32,F=64; final int n=ALPHABET.length(); long steps;
 final float[][] emb=new float[n][D], q=new float[D][D],k=new float[K*S][D],v=new float[K*S][D],o=new float[D][D],g=new float[F][D],u=new float[F][D],down=new float[D][F],w=new float[n][D];
 public NativeModel(){Random r=new Random(19);for(float[][] a:new float[][][]{emb,q,k,v,o,g,u,down,w})for(float[] row:a)for(int j=0;j<row.length;j++)row[j]=(float)(r.nextGaussian()*.12);}
 int id(char c){return ALPHABET.indexOf(Character.toLowerCase(c));}
 static float[] mul(float[][] a,float[] x){float[] y=new float[a.length];for(int i=0;i<a.length;i++)for(int j=0;j<x.length;j++)y[i]+=a[i][j]*x[j];return y;}
 static float[] norm(float[] x){double s=0;for(float z:x)s+=z*z;float a=(float)(1/Math.sqrt(s/x.length+1e-6));float[] y=x.clone();for(int i=0;i<y.length;i++)y[i]*=a;return y;}
 static void rope(float[] x,int p){for(int i=0;i<x.length;i+=2){double a=p*Math.pow(10000,-(i%S)/(double)S),c=Math.cos(a),s=Math.sin(a);float z=x[i];x[i]=(float)(z*c-x[i+1]*s);x[i+1]=(float)(z*s+x[i+1]*c);}}
 float[] features(List<Integer> ids){int t=ids.size();float[][] keys=new float[t][],vals=new float[t][];float[] query=null,x=null;for(int i=0;i<t;i++){x=emb[ids.get(i)].clone();float[] z=norm(x);keys[i]=mul(k,z);vals[i]=mul(v,z);rope(keys[i],i);if(i==t-1){query=mul(q,z);rope(query,i);}}float[] a=new float[D];for(int h=0;h<H;h++){int kh=h/(H/K);double[] score=new double[t];double max=-Double.MAX_VALUE,sum=0;for(int i=0;i<t;i++){for(int j=0;j<S;j++)score[i]+=query[h*S+j]*keys[i][kh*S+j];score[i]/=Math.sqrt(S);max=Math.max(max,score[i]);}for(int i=0;i<t;i++){score[i]=Math.exp(score[i]-max);sum+=score[i];}for(int i=0;i<t;i++)for(int j=0;j<S;j++)a[h*S+j]+=score[i]/sum*vals[i][kh*S+j];}float[] y=mul(o,a);for(int j=0;j<D;j++)x[j]+=y[j];float[] z=norm(x),gg=mul(g,z),uu=mul(u,z);for(int j=0;j<F;j++)gg[j]=(float)(gg[j]/(1+Math.exp(-gg[j]))*uu[j]);y=mul(down,gg);for(int j=0;j<D;j++)x[j]+=y[j];return norm(x);}
 static void append(List<Integer> a,int i){a.add(i);if(a.size()>C)a.remove(0);}
 double[] probs(float[] x){float[] logits=mul(w,x);double max=-Double.MAX_VALUE,sum=0;for(float z:logits)max=Math.max(max,z);double[] p=new double[n];for(int i=0;i<n;i++){p[i]=Math.exp(logits[i]-max);sum+=p[i];}for(int i=0;i<n;i++)p[i]/=sum;return p;}
 public void train(String s){List<Integer> a=new ArrayList<>();for(char c:s.toCharArray()){int next=id(c);if(next<0){a.clear();continue;}if(!a.isEmpty()){float[] x=features(a);double[] p=probs(x);for(int i=0;i<n;i++)for(int j=0;j<D;j++)w[i][j]+=.025f*((i==next?1:0)-p[i])*x[j];steps++;}append(a,next);}}
 public String generate(String prompt,int length){if(steps==0)return "Сначала загрузите учебный текст.";List<Integer>a=new ArrayList<>();for(char c:prompt.toCharArray())if(id(c)>=0)append(a,id(c));if(a.isEmpty())a.add(0);Random r=new Random();StringBuilder b=new StringBuilder();for(int z=0;z<Math.min(length,500);z++){double[] p=probs(features(a));double x=r.nextDouble();int i=0;while(i<n-1&&(x-=p[i])>0)i++;b.append(ALPHABET.charAt(i));append(a,i);}return b.toString();}
 public void save(OutputStream stream)throws IOException{DataOutputStream d=new DataOutputStream(stream);d.writeInt(0x4e583032);d.writeLong(steps);for(float[] row:w)for(float v:row)d.writeFloat(v);d.flush();}
 public void load(InputStream stream)throws IOException{DataInputStream d=new DataInputStream(stream);if(d.readInt()!=0x4e583032)throw new IOException("Формат весов V2");long count=d.readLong();if(count<0)throw new IOException("Шаги");float[][] tmp=new float[n][D];for(float[] row:tmp)for(int j=0;j<D;j++){row[j]=d.readFloat();if(!Float.isFinite(row[j]))throw new IOException("Веса");}for(int i=0;i<n;i++)System.arraycopy(tmp[i],0,w[i],0,D);steps=count;}
}
