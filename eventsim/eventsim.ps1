& java '-Duser.timezone=UTC' '-Dcom.sun.xml.bind.v2.bytecode.ClassTailor.noOptimize=true' `
    '-XX:+UseG1GC' '-XX:+UseStringDeduplication' '-Xmx8G' `
    -jar "$PSScriptRoot\target\eventsim-assembly-2.0.jar" @args
exit $LASTEXITCODE
