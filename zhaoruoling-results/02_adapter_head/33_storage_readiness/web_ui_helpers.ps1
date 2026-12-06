Add-Type -AssemblyName UIAutomationClient
function Get-NuDocument {
    $window=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]67760)
    $tabCondition=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::TabItem)
    $tabs=$window.FindAll([System.Windows.Automation.TreeScope]::Descendants,$tabCondition)
    $target=$null
    foreach($tab in $tabs){if($tab.Current.Name -match '^(Experiment-33|features|checkpoints|predictions|logs|manifests) - OneDrive'){$target=$tab;break}}
    if($null -eq $target){throw 'Experiment canary OneDrive tab not found'}
    ([System.Windows.Automation.SelectionItemPattern]$target.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern)).Select()
    $docCondition=New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,[System.Windows.Automation.ControlType]::Document)
    $deadline=(Get-Date).AddSeconds(15)
    do {
        $docs=$window.FindAll([System.Windows.Automation.TreeScope]::Descendants,$docCondition)
        foreach($doc in $docs){if($doc.Current.Name -match '^(Experiment-33|features|checkpoints|predictions|logs|manifests) - OneDrive'){return $doc}}
        Start-Sleep -Milliseconds 200
    } while((Get-Date) -lt $deadline)
    throw 'Expected OneDrive document did not become accessible'
}
function Find-NuControl($doc,$controlType,$name){
    $condition=New-Object System.Windows.Automation.AndCondition((New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,$controlType)),(New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty,$name)))
    return $doc.FindFirst([System.Windows.Automation.TreeScope]::Descendants,$condition)
}
