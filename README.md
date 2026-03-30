# SnapNote Code Utility

코드 작업 중 메모, 스크린샷, 변경 이력 백업을 한 번에 남길 수 있도록 만든 Windows용 데스크톱 유틸리티입니다. `tkinter` 기반 GUI로 동작하며, 감시 폴더의 텍스트 기반 소스 파일을 추적해서 변경 전 백업본과 diff를 자동 저장합니다.

## Repository Structure

```text
code_snapnote/
├─ src/                         # 소스코드
│  ├─ app.py
│  ├─ requirements.txt
│  └─ SnapNoteCodeUtility.spec
├─ build.bat                    # 빌드 및 릴리즈 ZIP 생성 스크립트
├─ release/                     # 제출용 ZIP 출력 폴더
├─ docs/
│  └─ project_report.html       # 단일 HTML 프로젝트 보고서
├─ dist/                        # 빌드 결과물(exe)
└─ README.md
```

## 주요 기능

- 감시 폴더의 코드 파일 변경 감지
- 변경 전 원본 백업 저장
- unified diff 자동 생성
- 태그 기반 수동 스냅샷 저장
- 빠른 메모 작성 및 Markdown 저장
- 전체 화면 스크린샷 저장
- 활동 이력 목록 조회 및 파일 열기

## 실행 환경

- 운영체제: Windows 10 또는 Windows 11
- Python: Python 3.11 이상 권장
- 패키지 관리자: `pip`
- 빌드 도구: `PyInstaller`
- 추가 라이브러리: `Pillow`

## 설치 절차

### 1. Python 환경에서 실행

프로젝트 루트(`code_snapnote`)에서 아래 명령을 실행합니다.

```powershell
py -m pip install --upgrade pip
py -m pip install -r src\requirements.txt
```

### 2. 실행 파일(EXE) 빌드

아래 배치 파일을 실행하면 EXE 생성과 ZIP 패키징을 한 번에 수행합니다.

```powershell
.\build.bat
```

생성 결과:

- 실행 파일: `dist\SnapNoteCodeUtility.exe`
- 제출용 폴더: `release\SnapNoteCodeUtility-1.0.0\`
- 제출용 ZIP: `release\SnapNoteCodeUtility-1.0.0.zip`

## 실행 방법

### A. Python으로 바로 실행

```powershell
py src\app.py
```

### B. EXE로 실행

1. `dist\SnapNoteCodeUtility.exe`를 실행합니다.
2. `Watch folder`에서 감시할 프로젝트 폴더를 선택합니다.
3. 필요하면 `Extensions`에서 감시 확장자를 수정합니다.
4. `Initial Scan`을 눌러 초기 파일 상태를 등록합니다.
5. 자동 추적이 필요하면 `Auto watch`를 켭니다.
6. 메모가 필요할 때 `Quick note`에 입력 후 `Save note`를 누릅니다.
7. 화면 기록이 필요할 때 `Capture screenshot`을 누릅니다.
8. 수동 변경 저장이 필요하면 `Tag`를 입력하고 `Save manual snapshot`을 누릅니다.

## 저장 데이터 구조

프로그램 실행 위치 기준으로 `snapnote_data` 폴더가 자동 생성됩니다.

- `snapnote_data\notes\`: 메모 파일
- `snapnote_data\screenshots\`: 스크린샷 이미지
- `snapnote_data\history\`: 변경 전 코드와 diff 기록
- `snapnote_data\activity_index.json`: UI 이력 인덱스
- `snapnote_data\config.json`: 마지막 실행 설정

코드 변경이 감지되면 아래 3종 파일이 저장됩니다.

- `*.before.*`: 변경 전 원본 백업
- `*.diff.txt`: 변경 내용 diff
- `*.meta.json`: 원본 경로, 저장 시각, 태그, 변경 라인 정보

## 종속 패키지 / DLL

- Python 실행 시 필요한 패키지:
  - `Pillow`
  - `pyinstaller` (빌드 시에만 필요)
- 현재 배포 방식은 `PyInstaller --onefile` 이므로 별도 DLL을 사용자가 수동 설치할 필요는 없습니다.

## 관리자 권한 필요 여부

- 기본 사용에는 관리자 권한이 필요하지 않습니다.
- 단, Windows 보호 경로(예: `C:\Program Files`, 일부 시스템 폴더)를 감시하거나 저장 대상으로 삼는 경우에는 관리자 권한이 필요할 수 있습니다.

## GitHub 업로드 권장 구성

GitHub 저장소에는 아래 내용을 포함하는 것을 권장합니다.

- `src/` 소스코드
- `README.md`
- `docs/project_report.html`
- GitHub Release 자산으로 `SnapNoteCodeUtility-1.0.0.zip` 업로드

## 한계

- 텍스트 기반 파일만 diff 추적 대상으로 가정합니다.
- 바이너리 파일 변경 추적은 지원하지 않습니다.
- 현재 UI 스크린샷 미리보기 기능은 없습니다.
- Git 자체의 버전 관리 기능을 대체하지는 않습니다.
