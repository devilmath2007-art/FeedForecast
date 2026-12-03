"""설치 없이 HWP 5 OLE/BodyText를 읽는 최소 읽기 전용 추출기."""
from pathlib import Path
import struct
import zlib


def extract(path):
    data=path.read_bytes()
    if data[:8]!=bytes.fromhex('d0cf11e0a1b11ae1'):raise ValueError('HWP OLE 형식이 아닙니다.')
    size=1<<struct.unpack_from('<H',data,30)[0]
    def sector(i):return data[(i+1)*size:(i+2)*size]
    fat_ids=list(struct.unpack_from('<109I',data,76));nxt=struct.unpack_from('<I',data,68)[0]
    while nxt<0xfffffffa:
        a=struct.unpack('<%dI'%(size//4),sector(nxt));fat_ids.extend(a[:-1]);nxt=a[-1]
    fat=[]
    for i in fat_ids:
        if i<0xfffffffa:fat.extend(struct.unpack('<%dI'%(size//4),sector(i)))
    def chain(i,table,reader):
        result=bytearray();seen=set()
        while i<0xfffffffa:
            if i in seen:raise ValueError('OLE 순환 체인')
            seen.add(i);result.extend(reader(i));i=table[i]
        return bytes(result)
    directory=chain(struct.unpack_from('<I',data,48)[0],fat,sector);entries=[]
    for pos in range(0,len(directory),128):
        e=directory[pos:pos+128];n=struct.unpack_from('<H',e,64)[0]
        entries.append((e[:max(0,n-2)].decode('utf-16le'),e[66],struct.unpack_from('<I',e,116)[0],struct.unpack_from('<Q',e,120)[0]))
    root=entries[0];mini=chain(root[2],fat,sector)[:root[3]]
    raw=chain(struct.unpack_from('<I',data,60)[0],fat,sector);mini_fat=struct.unpack('<%dI'%(len(raw)//4),raw)
    def read(e):return (chain(e[2],mini_fat,lambda i:mini[i*64:(i+1)*64]) if e[3]<4096 else chain(e[2],fat,sector))[:e[3]]
    header=read(next(e for e in entries if e[0]=='FileHeader'));flags=struct.unpack_from('<I',header,36)[0]
    if flags&2:raise ValueError('암호화 HWP는 읽을 수 없습니다.')
    sections=[e for e in entries if e[0].startswith('Section') and e[1]==2]
    paragraphs=[]
    for entry in sorted(sections,key=lambda e:int(e[0][7:])):
        raw=read(entry);raw=zlib.decompress(raw,-15) if flags&1 else raw
        paragraphs.append('### '+entry[0]);pos=0
        while pos+4<=len(raw):
            h=struct.unpack_from('<I',raw,pos)[0];pos+=4;tag=h&1023;length=h>>20
            if length==4095:length=struct.unpack_from('<I',raw,pos)[0];pos+=4
            payload=raw[pos:pos+length];pos+=length
            if tag!=67:continue
            units=struct.unpack('<%dH'%(len(payload)//2),payload);i=0;clean=[]
            while i<len(units):
                code=units[i]
                # 확장/인라인 제어 문자는 식별자와 매개변수를 포함한 8단위다.
                if code in set(range(1,10))|{11,12}|set(range(14,24)):
                    if code==9:clean.append('\t')
                    i+=8;continue
                if code in [10,13]:clean.append('\n')
                elif code>=32:clean.append(chr(code))
                i+=1
            paragraphs.append(''.join(clean).strip())
    return '\n'.join(paragraphs)

if __name__=='__main__':
    root=Path(__file__).resolve().parent.parent
    source=next((root/'data').glob('*.hwp'))
    text=extract(source)
    (Path(__file__).parent/'design_extracted.txt').write_text(text,encoding='utf-8')
    print(f'추출 완료: {len(text)}문자, 22개 TABLE 표식 확인={text.count("TABLE ")==22}')
