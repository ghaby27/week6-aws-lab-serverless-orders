# Generates architecture.drawio (draw.io, AWS 4 icons) for the Week 6 lab.
# Four pages, each read top to bottom, in the style of the Week 3 / Week 5 diagrams:
#   1 Overview   2 Order placed -> riders alerted   3 Delivery + photo -> customer alerted   4 Failures + deploy
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File docs/build-diagram.ps1
$ErrorActionPreference = 'Stop'
function Esc([string]$s) { [System.Security.SecurityElement]::Escape($s) }
function N([int]$n) { "&#$(9311 + $n);" }   # circled step number

# ---------- styles (copied from the Week 5 diagram) ----------
$iconBase = 'sketch=0;points=[];outlineConnect=0;fontColor=#232F3E;gradientColor=none;strokeColor=#ffffff;dashed=0;html=1;fontSize=11;fontStyle=0;aspect=fixed;shape=mxgraph.aws4.resourceIcon;labelBackgroundColor=#ffffff;'
$pos = @{
  b = 'verticalLabelPosition=bottom;verticalAlign=top;align=center;'
  r = 'labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=6;'
  l = 'labelPosition=left;verticalLabelPosition=middle;align=right;verticalAlign=middle;spacingRight=6;'
  t = 'verticalLabelPosition=top;verticalAlign=bottom;align=center;'
}
$col = @{ compute = '#ED7100'; db = '#C925D1'; integ = '#E7157B'; storage = '#7AA116'; sec = '#DD344C'; mgmt = '#E7157B'; net = '#8C4FFF' }
$awsGroup = 'points=[];outlineConnect=0;gradientColor=none;html=1;whiteSpace=wrap;fontSize=12;fontStyle=0;container=0;pointerEvents=0;collapsible=0;recursiveResize=0;shape=mxgraph.aws4.group;verticalAlign=top;align=left;spacingLeft=30;'
$S = @{
  cloud   = $awsGroup + 'grIcon=mxgraph.aws4.group_aws_cloud_alt;strokeColor=#232F3E;fillColor=none;fontColor=#232F3E;dashed=0;'
  region  = $awsGroup + 'grIcon=mxgraph.aws4.group_region;strokeColor=#00A4A6;fillColor=none;fontColor=#147EBA;dashed=1;'
  public  = $awsGroup + 'grIcon=mxgraph.aws4.group_security_group;grStroke=0;strokeColor=#7AA116;fillColor=#F2F6E8;fontColor=#248814;dashed=0;fontSize=11;'
  service = 'rounded=1;arcSize=3;whiteSpace=wrap;html=1;fillColor=#F7F9FA;strokeColor=#879196;dashed=1;verticalAlign=top;align=left;spacingLeft=10;spacingTop=2;fontSize=11;fontStyle=1;fontColor=#232F3E;'
  bus     = 'rounded=1;arcSize=10;whiteSpace=wrap;html=1;fillColor=#FDF2F8;strokeColor=#E7157B;strokeWidth=1.5;fontSize=11;fontColor=#232F3E;align=center;verticalAlign=middle;'
  github  = 'rounded=1;arcSize=4;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#232F3E;verticalAlign=top;align=left;spacingLeft=10;fontColor=#232F3E;fontSize=12;fontStyle=1;'
  card    = 'rounded=1;whiteSpace=wrap;html=1;fillColor=#ffffff;fontSize=11;strokeColor=#232F3E;align=left;spacing=8;'
  text    = 'text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize=11;fontColor=#232F3E;'
  title   = 'text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontColor=#232F3E;fontSize=15;'
  legend  = 'text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize=11;fontColor=#232F3E;fillColor=#ffffff;strokeColor=#AAB7B8;spacing=8;'
  note    = 'text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize=11;fontColor=#232F3E;fillColor=#ffffff;strokeColor=#AAB7B8;spacing=10;'
}
$edgeBase = 'edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=block;endFill=1;fontSize=11;labelBackgroundColor=#ffffff;'
$E = @{
  pub   = $edgeBase + 'strokeColor=#248814;strokeWidth=2.5;fontColor=#248814;'
  call  = $edgeBase + 'strokeColor=#5d6973;strokeWidth=1.5;fontColor=#5d6973;'
  event = $edgeBase + 'strokeColor=#E7157B;strokeWidth=2;fontColor=#B0084D;dashed=1;'
  email = $edgeBase + 'strokeColor=#ED7100;strokeWidth=2;fontColor=#ED7100;'
  aux   = $edgeBase + 'strokeColor=#879196;strokeWidth=1;fontColor=#5d6973;dashed=1;dashPattern=2 3;'
  fail  = $edgeBase + 'strokeColor=#D13212;strokeWidth=2;fontColor=#D13212;dashed=1;'
  build = $edgeBase + 'strokeColor=#5d6973;strokeWidth=1.5;fontColor=#5d6973;'
}
$legendKey = @{
  pub   = "<font color='#248814'>&#9473;&#9473;</font> browser to AWS (HTTPS)"
  call  = "<font color='#5d6973'>&#9473;&#9473;</font> call inside one service"
  event = "<font color='#E7157B'>&#9549;&#9549;</font> event (async, via the bus)"
  email = "<font color='#ED7100'>&#9473;&#9473;</font> email to a person"
  aux   = "<font color='#879196'>&#8943;&#8943;</font> lookup / metric"
  fail  = "<font color='#D13212'>&#9549;&#9549;</font> failure path"
  build = "<font color='#5d6973'>&#9473;&#9473;</font> build and deploy"
  band  = "<font color='#7AA116'>&#9632;</font> public endpoints (all else private)"
}

# ---------- cell helpers (write to the current page) ----------
$script:cells = $null
$pages = New-Object System.Collections.Generic.List[string]
function Cell([string]$xml) { $script:cells.Add($xml) }
function Box($id, $x, $y, $w, $h, $label, $style) {
  Cell "<mxCell id=`"$id`" value=`"$(Esc $label)`" style=`"$style`" vertex=`"1`" parent=`"1`"><mxGeometry x=`"$x`" y=`"$y`" width=`"$w`" height=`"$h`" as=`"geometry`"/></mxCell>"
}
function Icon($id, $x, $y, $res, $kind, $label, $p = 'b') {
  Box $id $x $y 48 48 $label ($iconBase + $pos[$p] + "fillColor=$($col[$kind]);resIcon=mxgraph.aws4.$res;")
}
function Person($id, $x, $y, $label, $p = 't') {
  $st = 'sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;strokeColor=none;dashed=0;html=1;fontSize=11;fontStyle=1;aspect=fixed;pointerEvents=1;labelBackgroundColor=#ffffff;fillColor=#232F3E;shape=mxgraph.aws4.user;' + $pos[$p]
  Box $id $x $y 48 48 $label $st
}
function Edge($id, $src, $dst, $kind, $label, $extra = '', $points = @()) {
  $pts = ''
  if ($points.Count) { $pts = '<Array as="points">' + (($points | ForEach-Object { "<mxPoint x=`"$($_[0])`" y=`"$($_[1])`"/>" }) -join '') + '</Array>' }
  Cell "<mxCell id=`"$id`" value=`"$(Esc $label)`" style=`"$($E[$kind])$extra`" edge=`"1`" parent=`"1`" source=`"$src`" target=`"$dst`"><mxGeometry relative=`"1`" as=`"geometry`">$pts</mxGeometry></mxCell>"
}
function Legend($x, $y, $w, $keys) {
  $body = '<b>Legend</b><br>' + (($keys | ForEach-Object { $legendKey[$_] }) -join '<br>')
  Box legend $x $y $w (26 + 17 * $keys.Count) $body $S.legend
}
function StartPage { $script:cells = New-Object System.Collections.Generic.List[string] }
function EndPage($id, $name, $w, $h) {
  $pages.Add(@"
  <diagram id="$id" name="$name">
    <mxGraphModel dx="1600" dy="1200" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="$w" pageHeight="$h" math="0" shadow="0">
      <root>
        <mxCell id="0"/>
        <mxCell id="1" parent="0"/>
        $($script:cells -join "`n        ")
      </root>
    </mxGraphModel>
  </diagram>
"@)
}

# =====================================================================
# PAGE 1  Overview: every part, who is public, how services talk
# =====================================================================
StartPage
Box title 20 14 900 24 '<b>Onward Logistics · Serverless order and delivery service (Week 6)</b> · 1/4 Overview' $S.title
Legend 1210 14 240 @('pub', 'call', 'event', 'build', 'band')
Person users 376 60 'Customers &amp; riders (browser)'

Box cloud  20 150 1170 940 'AWS Cloud · account onward-logistics' $S.cloud
Box region 40 190 890 880 'Region eu-west-1 (Ireland) · test · stack onward-test-orders' $S.region
Box prod   950 190 220 150 'Region eu-central-1 (Frankfurt) · prod · stack onward-prod-orders' $S.region
Box prodNote 965 255 195 70 'Same template and package as<br>test, deployed only after test<br>passes. Own site, users, data.' $S.text

# public endpoints
Box band 60 220 680 160 'Public endpoints · HTTPS (everything else is private)' $S.public
Icon amplify 116 262 'amplify' 'sec' '<b>Amplify Hosting</b><br>one web app, both roles'
Icon cognito 376 262 'cognito' 'sec' '<b>Cognito</b> user pool<br>groups: customers, riders<br>riders seeded, no sign-up'
Icon apigw 636 262 'api_gateway' 'net' '<b>API Gateway</b> (REST)<br>Cognito authorizer<br>group check per route' 'l'
Edge o1 users amplify pub "$(N 1) load app" 'exitX=0;exitY=0.5;entryX=0.5;entryY=0;' @(, @(140, 84))
Edge o2 users cognito pub "$(N 2) sign in"
Edge o3 users apigw pub "$(N 3) API calls + token" 'exitX=1;exitY=0.5;entryX=0.5;entryY=0;' @(, @(660, 84))

# services
Box gOrders 60 420 330 250 'Orders service · owns the orders table' $S.service
Icon oApi 90 460 'lambda' 'compute' '<b>orders-api</b><br>Lambda'
Icon oTbl 200 460 'dynamodb' 'db' '<b>orders</b><br>DynamoDB'
Icon oPipe 310 460 'lambda' 'compute' '<b>orders-outbox</b><br>Lambda'
Icon oQ 90 580 'sqs' 'integ' 'status queue<br>+ DLQ'
Icon oFn 200 580 'lambda' 'compute' '<b>status-updater</b><br>Lambda'
Edge oc1 oApi oTbl call ''
Edge oc2 oTbl oPipe call ''
Edge oc3 oQ oFn call ''

Box gDeliv 410 420 330 250 'Deliveries service · own table, no customer email' $S.service
Icon dApi 440 460 'lambda' 'compute' '<b>deliveries-api</b><br>Lambda'
Icon dTbl 550 460 'dynamodb' 'db' '<b>deliveries</b><br>DynamoDB'
Icon dPipe 660 460 'lambda' 'compute' '<b>deliveries-outbox</b><br>Lambda'
Icon dQ 440 580 'sqs' 'integ' 'intake queue<br>+ DLQ'
Icon dFn 550 580 'lambda' 'compute' '<b>delivery-intake</b><br>Lambda'
Icon photos 660 580 's3' 'storage' '<b>S3 photos</b><br>private bucket'
Edge dc1 dApi dTbl call ''
Edge dc2 dTbl dPipe call ''
Edge dc3 dQ dFn call ''

Edge o4 apigw gOrders call 'customer routes' 'exitX=0.5;exitY=1;entryX=0.5;entryY=0;' @(@(660, 400), @(225, 400))
Edge o5 apigw gDeliv call 'rider routes' 'exitX=0.5;exitY=1;entryX=0.5;entryY=0;' @(@(660, 400), @(575, 400))

# bus
Box bus 60 720 680 60 '<b>Amazon EventBridge</b> · bus onward-test-events · archive keeps every event for replay' $S.bus
Icon busIcon 72 726 'eventbridge' 'integ' ''
Edge p1 gOrders bus event 'OrderPlaced' 'exitX=0.75;exitY=1;entryX=0.363;entryY=0;'
Edge p2 bus gOrders event 'OrderDelivered' 'exitX=0.121;exitY=0;entryX=0.25;entryY=1;'
Edge p3 gDeliv bus event 'OrderDelivered' 'exitX=0.25;exitY=1;entryX=0.635;entryY=0;'
Edge p4 bus gDeliv event 'OrderPlaced' 'exitX=0.878;exitY=0;entryX=0.75;entryY=1;'

# alerts
Box gRider 60 830 330 220 'Rider alerts' $S.service
Icon rQ 90 870 'sqs' 'integ' 'rider-alerts<br>queue + DLQ'
Icon rFn 200 870 'lambda' 'compute' '<b>rider-notifier</b><br>idempotent'
Icon rSns 310 870 'sns' 'integ' '<b>SNS</b> riders<br>email to all'
Icon rIdem 200 975 'dynamodb' 'db' 'sent-log table'
Edge rc1 rQ rFn call ''
Edge rc2 rFn rSns call ''

Box gCust 410 830 330 220 'Customer alerts' $S.service
Icon cQ 440 870 'sqs' 'integ' 'customer-alerts<br>queue + DLQ'
Icon cFn 550 870 'lambda' 'compute' '<b>customer-notifier</b><br>idempotent'
Icon cSes 660 870 'simple_email_service' 'integ' '<b>SES</b><br>that customer'
Icon cIdem 550 975 'dynamodb' 'db' 'sent-log table'
Edge cc1 cQ cFn call ''
Edge cc2 cFn cSes call ''
Edge p5 bus gRider event 'OrderPlaced' 'exitX=0.243;exitY=1;entryX=0.5;entryY=0;'
Edge p6 bus gCust event 'OrderDelivered' 'exitX=0.757;exitY=1;entryX=0.5;entryY=0;'

# operations column
Box gOps 760 220 160 540 'Operations &amp; security' $S.service
Icon cw 816 245 'cloudwatch_2' 'mgmt' '<b>CloudWatch</b><br>alarm on every DLQ'
Icon iam 816 335 'identity_and_access_management' 'sec' '<b>IAM</b><br>one role per function'
Icon ssm 816 425 'systems_manager' 'mgmt' '<b>Parameter Store</b><br>emails, pipeline settings'
Icon pipe 816 530 'codepipeline' 'mgmt' '<b>CodePipeline</b><br>test, build, deploy'
Icon cfn 816 650 'cloudformation' 'mgmt' '<b>CloudFormation</b><br>SAM stack'

# GitHub
Box gh 1210 552 240 160 'GitHub' $S.github
Box ghRepo 1225 587 210 105 '<b>Repo</b> week6-aws-lab-serverless-orders<br>SAM template, Python, web app<br>Actions: tests on pull requests only' $S.card
Edge b1 ghRepo pipe build 'push to main (CodeConnections)' 'exitX=0;exitY=0.5;entryX=1;entryY=0.8;' @(@(1100, 640), @(1100, 568))
Edge b3 pipe cfn build '' 'exitX=0.5;exitY=1;entryX=0.5;entryY=0;'
Edge b2 pipe prod build 'then deploy prod' 'exitX=1;exitY=0.2;entryX=0.5;entryY=1;' @(, @(1060, 540))
EndPage 'p1' '1 Overview' 1470 1110

# =====================================================================
# PAGE 2  Order placed -> riders alerted (customer flow)
# =====================================================================
StartPage
Box title 20 14 900 24 '<b>Onward Logistics · Order placed &#8594; riders alerted (Week 6)</b> · 2/4' $S.title
Person customer 300 60 'Customer (browser)'
Box cloud 20 150 1150 1180 'AWS Cloud · account onward-logistics' $S.cloud
Box region 40 190 1110 1120 'Region eu-west-1 (Ireland) · test · stack onward-test-orders' $S.region

Box band 60 220 720 250 'Public endpoints · HTTPS' $S.public
Icon amplify 100 250 'amplify' 'sec' '<b>Amplify Hosting</b><br>web app'
Icon cognito 300 250 'cognito' 'sec' '<b>Cognito</b> user pool<br>self sign-up &#8594; customers' 'r'
Icon postconf 300 370 'lambda' 'compute' '<b>post-confirmation</b> Lambda<br>adds user to customers<br>asks SES to verify email' 'r'
Icon sesv 100 370 'simple_email_service' 'integ' '<b>SES</b><br>verification email'
Icon apigw 560 250 'api_gateway' 'net' '<b>API Gateway</b><br>Cognito authorizer<br>POST /orders: customers' 'r'
Edge a1 customer amplify pub "$(N 1) load app" 'exitX=0;exitY=0.5;entryX=0.5;entryY=0;' @(, @(124, 84))
Edge a2 customer cognito pub "$(N 2) sign up / sign in"
Edge a3 customer apigw pub "$(N 3) POST /orders + token" 'exitX=1;exitY=0.5;entryX=0.5;entryY=0;' @(, @(584, 84))
Edge a2b cognito postconf call 'trigger'
Edge a2c postconf sesv call 'verify address'

Box gOrders 500 490 300 330 'Orders service' $S.service
Icon oApi 560 530 'lambda' 'compute' '<b>orders-api</b> Lambda<br>checks the order' 'r'
Icon oTbl 560 640 'dynamodb' 'db' '<b>DynamoDB</b> onward-test-orders<br>stream on' 'r'
Icon oPipe 560 750 'lambda' 'compute' '<b>orders-outbox</b> Lambda<br>new row &#8594; OrderPlaced' 'r'
Edge a4 apigw oApi call "$(N 4) customers only"
Edge a5 oApi oTbl call "$(N 5) save order"
Edge a6 oTbl oPipe call "$(N 6) change stream"

Icon bus 560 860 'eventbridge' 'integ' '<b>EventBridge</b> bus onward-test-events<br>archive for replay' 'r'
Edge a7 oPipe bus event "$(N 7) OrderPlaced"

Box gRider 60 960 440 330 'Rider alerts' $S.service
Icon rQ 300 1000 'sqs' 'integ' 'rider-alerts queue<br>3 tries, then DLQ' 'r'
Icon rFn 300 1110 'lambda' 'compute' '<b>rider-notifier</b> Lambda<br>skips orders already sent' 'r'
Icon rSns 300 1220 'sns' 'integ' '<b>SNS</b> topic onward-test-riders<br>email subscriptions' 'r'
Icon rIdem 100 1110 'dynamodb' 'db' '<b>sent-log</b> table<br>(idempotency)'
Edge a8a bus rQ event "$(N 8) rule" 'exitX=0.25;exitY=1;entryX=0.5;entryY=0;' @(@(572, 935), @(324, 935))
Edge r1 rQ rFn call ''
Edge r2 rFn rIdem aux 'check + record'
Edge a9 rFn rSns call "$(N 9) publish once"

Box gDeliv 760 960 370 330 'Deliveries service' $S.service
Icon dQ 820 1000 'sqs' 'integ' 'delivery-intake queue<br>3 tries, then DLQ' 'r'
Icon dFn 820 1110 'lambda' 'compute' '<b>delivery-intake</b> Lambda<br>one job per order id' 'r'
Icon dTbl 820 1220 'dynamodb' 'db' '<b>DynamoDB</b> onward-test-deliveries<br>open job, no customer email' 'r'
Edge a8b bus dQ event "$(N 8) rule" 'exitX=0.75;exitY=1;entryX=0.5;entryY=0;' @(@(596, 935), @(844, 935))
Edge d1 dQ dFn call ''
Edge a9b dFn dTbl call "$(N 9) open job"

Person riders 300 1370 'Riders (each confirmed the email)' 'r'
Edge a10 rSns riders email "$(N 10) email: new order to deliver"
Legend 880 1350 270 @('pub', 'call', 'event', 'email', 'aux', 'band')
EndPage 'p2' '2 Order to riders' 1170 1480

# =====================================================================
# PAGE 3  Delivery + photo -> customer alerted (rider flow)
# =====================================================================
StartPage
Box title 20 14 900 24 '<b>Onward Logistics · Delivery and photo &#8594; customer alerted (Week 6)</b> · 3/4' $S.title
Person rider 300 60 'Rider (browser, seeded account)'
Box cloud 20 150 1150 1110 'AWS Cloud · account onward-logistics' $S.cloud
Box region 40 190 1110 1050 'Region eu-west-1 (Ireland) · test · stack onward-test-orders' $S.region

Box band 60 220 720 160 'Public endpoints · HTTPS' $S.public
Icon amplify 100 250 'amplify' 'sec' '<b>Amplify Hosting</b><br>web app'
Icon cognito 300 250 'cognito' 'sec' '<b>Cognito</b><br>riders group (seeded)' 'r'
Icon apigw 560 250 'api_gateway' 'net' '<b>API Gateway</b><br>Cognito authorizer<br>/deliveries: riders only' 'r'
Edge b1 rider amplify pub "$(N 1) open app" 'exitX=0;exitY=0.5;entryX=0.5;entryY=0;' @(, @(124, 84))
Edge b2 rider cognito pub "$(N 2) sign in (no sign-up)"
Edge b3 rider apigw pub "$(N 3) list jobs, get upload URL, complete" 'exitX=1;exitY=0.75;entryX=0.5;entryY=0;' @(, @(584, 96))

Box gDeliv 340 420 790 330 'Deliveries service' $S.service
Icon dApi 560 460 'lambda' 'compute' '<b>deliveries-api</b> Lambda<br>open list · upload URL · complete' 'l'
Icon dTbl 560 570 'dynamodb' 'db' '<b>DynamoDB</b> onward-test-deliveries<br>stream on' 'l'
Icon dPipe 560 680 'lambda' 'compute' '<b>deliveries-outbox</b> Lambda<br>Delivered &#8594; OrderDelivered' 'l'
Icon photos 1000 570 's3' 'storage' '<b>S3</b> onward-test-photos<br>Block Public Access · encrypted<br>upload URL valid 5 min'
Edge b4 apigw dApi call "$(N 4) riders only"
Edge b4b dApi photos call 'sign upload URL' 'exitX=1;exitY=0.5;entryX=0;entryY=0.5;' @(@(700, 484), @(700, 594))
Edge b5 rider photos pub "$(N 5) PUT photo straight to S3 (never through the API)" 'exitX=1;exitY=0.25;entryX=0.5;entryY=0;' @(, @(1024, 72))
Edge b6 dApi dTbl call "$(N 6) mark Delivered"
Edge b7 dTbl dPipe call "$(N 7) change stream"

Icon bus 560 790 'eventbridge' 'integ' '<b>EventBridge</b> bus onward-test-events<br>archive for replay' 'r'
Edge b8 dPipe bus event "$(N 8) OrderDelivered"

Box gCust 60 890 440 330 'Customer alerts' $S.service
Icon cQ 300 930 'sqs' 'integ' 'customer-alerts queue<br>3 tries, then DLQ' 'r'
Icon cFn 300 1040 'lambda' 'compute' '<b>customer-notifier</b> Lambda<br>email looked up in Cognito<br>skips if already sent' 'r'
Icon cSes 300 1150 'simple_email_service' 'integ' '<b>SES</b><br>verified address only' 'r'
Icon cIdem 100 1040 'dynamodb' 'db' '<b>sent-log</b> table<br>(idempotency)'
Edge b9a bus cQ event "$(N 9) rule" 'exitX=0.25;exitY=1;entryX=0.5;entryY=0;' @(@(572, 865), @(324, 865))
Edge c1 cQ cFn call ''
Edge c2 cFn cIdem aux 'check + record'
Edge b10 cFn cSes call "$(N 10) send"

Box gOrders 760 890 370 330 'Orders service' $S.service
Icon oQ 820 930 'sqs' 'integ' 'order-status queue<br>3 tries, then DLQ' 'r'
Icon oFn 820 1040 'lambda' 'compute' '<b>order-status-updater</b><br>Lambda' 'r'
Icon oTbl 820 1150 'dynamodb' 'db' '<b>DynamoDB</b> onward-test-orders<br>status = Delivered' 'r'
Edge b9b bus oQ event "$(N 9) rule" 'exitX=0.75;exitY=1;entryX=0.5;entryY=0;' @(@(596, 865), @(844, 865))
Edge o1 oQ oFn call ''
Edge b10b oFn oTbl call "$(N 10) update"

Person customer 300 1290 'Customer who placed the order' 'r'
Edge b11 cSes customer email "$(N 11) email: order delivered"
Legend 880 1280 270 @('pub', 'call', 'event', 'email', 'aux', 'band')
EndPage 'p3' '3 Delivery to customer' 1170 1400

# =====================================================================
# PAGE 4  Failure handling + deployment
# =====================================================================
StartPage
Box title 20 14 760 24 '<b>Onward Logistics · Failure handling and deployment (Week 6)</b> · 4/4' $S.title
Legend 860 14 250 @('call', 'fail', 'aux', 'email', 'build')

Box cloud 20 70 820 640 'AWS Cloud · account onward-logistics' $S.cloud
Box region 40 110 780 580 'Region eu-west-1 (Ireland) · test (prod is identical)' $S.region
Box gRetry 60 150 740 520 'Every queue is built the same way (example: rider alerts)' $S.service
Icon bus 330 190 'eventbridge' 'integ' '<b>EventBridge</b> rule<br>retries the queue for up to 24 h' 'r'
Icon ruleDlq 100 190 'sqs' 'integ' '<b>rule DLQ</b><br>queue unreachable'
Icon q 330 320 'sqs' 'integ' '<b>rider-alerts</b> queue<br>keeps messages 14 days' 'l'
Icon dlq 600 320 'sqs' 'integ' '<b>rider-alerts DLQ</b><br>keeps the failed message' 'r'
Icon fn 330 450 'lambda' 'compute' '<b>rider-notifier</b><br>returns only the failed<br>messages (partial batch)' 'r'
Icon idem 100 450 'dynamodb' 'db' '<b>sent-log</b> table<br>order id there &#8594; skip'
Icon sns 330 580 'sns' 'integ' '<b>SNS</b> email to riders' 'l'
Icon alarm 600 580 'cloudwatch_2' 'mgmt' '<b>CloudWatch alarm</b><br>any message in a DLQ<br>&#8594; email to the owner' 'r'
Edge f0 bus ruleDlq fail 'after 24 h'
Edge f1 bus q call "$(N 1) OrderPlaced"
Edge f2 q fn call "$(N 2) deliver, retry on error"
Edge f3 q dlq fail "$(N 3) after the 3rd failure" 'exitX=1;exitY=0.3;entryX=0;entryY=0.3;'
Edge f5 dlq q aux "$(N 5) redrive after the fix" 'exitX=0;exitY=0.75;entryX=1;entryY=0.75;'
Edge f4 fn idem aux "$(N 4) check, then record"
Edge f6 fn sns call 'send once'
Edge f7 dlq alarm aux 'message count'

Box gh 20 750 820 140 'GitHub · week6-aws-lab-serverless-orders' $S.github
Box repo 40 790 320 80 '<b>Repo</b><br>template.yaml (SAM) · Python functions · web app<br>no keys or tokens committed' $S.card
Box actions 480 790 340 80 '<b>GitHub Actions</b> (ci.yml)<br>tests on pull requests only<br>deploys nothing' $S.card
Edge g1 repo actions build 'pull request'

Box cloud2 20 940 820 370 'AWS Cloud · account onward-logistics' $S.cloud
Box pipe 40 980 780 110 'AWS CodePipeline · onward-orders · runs in eu-west-1 · built once, promoted test &#8594; prod' $S.service
Box s1 56 1012 136 66 '<b>Source</b><br>main branch<br>CodeConnections' $S.card
Box s2 208 1012 136 66 '<b>Unit test</b><br>pytest, sam validate<br>CodeBuild' $S.card
Box s3 360 1012 136 66 '<b>Build</b><br>sam build, package<br>once, both Regions' $S.card
Box s4 512 1012 136 66 '<b>Deploy test</b><br>CloudFormation<br>+ publish web app' $S.card
Box s5 664 1012 136 66 '<b>Deploy prod</b><br>same package<br>+ publish web app' $S.card
Edge g2 repo s1 build 'push to main' 'exitX=0.5;exitY=1;entryX=0;entryY=0.5;' @(@(200, 910), @(30, 910), @(30, 1045))
Edge s12 s1 s2 build ''
Edge s23 s2 s3 build ''
Edge s34 s3 s4 build ''
Edge s45 s4 s5 build ''

Box rTest 40 1120 380 170 'Region eu-west-1 (Ireland) · test' $S.region
Box rProd 440 1120 380 170 'Region eu-central-1 (Frankfurt) · prod' $S.region
Icon ssmT 75 1175 'systems_manager' 'mgmt' '<b>Parameter Store</b><br>emails, pipeline<br>settings'
Icon cfnT 317 1175 'cloudformation' 'mgmt' '<b>CloudFormation</b><br>onward-test-orders'
Icon ampT 196 1175 'amplify' 'sec' '<b>Amplify Hosting</b><br>test web app'
Icon ssmP 475 1175 'systems_manager' 'mgmt' '<b>Parameter Store</b><br>emails'
Icon cfnP 717 1175 'cloudformation' 'mgmt' '<b>CloudFormation</b><br>onward-prod-orders'
Icon ampP 596 1175 'amplify' 'sec' '<b>Amplify Hosting</b><br>prod web app'
Edge g3 s4 cfnT build 'deploy' 'exitX=0.25;exitY=1;entryX=0.5;entryY=0;' @(@(546, 1100), @(341, 1100))
Edge g4 s5 cfnP build 'deploy' 'exitX=0.5735;exitY=1;entryX=0.5;entryY=0;'
EndPage 'p4' '4 Failures and deploy' 1130 1330

# ---------- write ----------
$xml = "<mxfile host=`"app.diagrams.net`" agent=`"onward-week6`">`n" + ($pages -join "`n") + "`n</mxfile>`n"
$out = Join-Path $PSScriptRoot 'architecture.drawio'
[IO.File]::WriteAllText($out, $xml, (New-Object Text.UTF8Encoding $false))
$doc = [xml](Get-Content $out -Raw -Encoding UTF8)   # fails loudly if the XML is malformed
"wrote $out : " + (($doc.mxfile.diagram | ForEach-Object { "$($_.name) ($($_.mxGraphModel.root.mxCell.Count) cells)" }) -join ', ')
