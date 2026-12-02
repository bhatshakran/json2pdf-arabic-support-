$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$version = '8.9'
$jarHash = '498495120a03b9a6ab5d155f5de3c8f0d986a449153702fb80fc80e134484f17'
$wrapperDir = Join-Path $root 'gradle\wrapper'
$jar = Join-Path $wrapperDir 'gradle-wrapper.jar'
$base = "https://raw.githubusercontent.com/gradle/gradle/v$version.0"
if (!(Test-Path $jar) -or (Get-FileHash $jar -Algorithm SHA256).Hash -ne $jarHash) {
    $temp = "$jar.download"
    Invoke-WebRequest -UseBasicParsing "$base/gradle/wrapper/gradle-wrapper.jar" -OutFile $temp
    if ((Get-FileHash $temp -Algorithm SHA256).Hash -ne $jarHash) {
        Remove-Item $temp -Force
        throw 'Gradle wrapper JAR checksum mismatch.'
    }
    Move-Item $temp $jar -Force
}
# Download the upstream launchers; the project already pins the distribution checksum.
Invoke-WebRequest -UseBasicParsing "$base/gradlew" -OutFile (Join-Path $root 'gradlew')
Invoke-WebRequest -UseBasicParsing "$base/gradlew.bat" -OutFile (Join-Path $root 'gradlew.bat')
Write-Host 'Gradle wrapper ready. Open this project in Android Studio or run .\gradlew.bat assembleDebug.'
