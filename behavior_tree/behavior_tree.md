# Behavior tree

Generated from `py_trees_draft.py`.

Each parent points only to its first child; each child then points to its next sibling.
Solid arrow = first child. Dashed arrow = next sibling (tried after it, in order).

Legend: `?` Selector (first non-failing child wins), `→` Sequence (stops at first failure),
`*` memory=True (resumes at the running child), rounded = condition, rectangle = action.

```mermaid
flowchart TD
    %% Child edges are declared before sibling edges so children land on the left.
    root{{"? Priorities"}}
    root --> evit{{"→ Evitement"}}

    %% Evitement
    evit --> obst(["ObstacleClose<br/>distance &lt; 0.4 m"])
    obst -.-> avoid["AvoidObstacle"]
    evit -.-> bat{{"→ Battery"}}

    %% Battery
    bat --> needs(["NeedsCharge<br/>on &lt; 0.2, off ≥ 0.95"])
    needs -.-> h2r{{"→* HomeToRecharge"}}
    h2r --> gh1["GoHome"]
    gh1 -.-> rc1["Recharge"]
    bat -.-> acq{{"→ Acquisition"}}

    %% Acquisition
    acq --> notacq(["NotAcquired"])
    notacq -.-> etr{{"→* ExploreThenRecharge"}}
    etr --> explore["ExploreMap<br/>until coverage = 1"]
    explore -.-> hae{{"→* HomeAfterExplore"}}
    hae --> gh2["GoHome"]
    gh2 -.-> rc2["Recharge"]
    hae -.-> mark["MarkAcquired<br/>acquisition_done = true"]
    acq -.-> search{{"→ Search"}}

    %% Search
    search --> notfound(["NotFound"])
    notfound -.-> left(["DestinationsLeft<br/>goal_index &lt; 3"])
    left -.-> nav{{"→ Navigation"}}
    nav --> path["ComputePath"]
    path -.-> follow["FollowPath<br/>until goal_distance &lt; 0.1 m"]
    follow -.-> inf["Inference"]
    inf -.-> chk{{"? CheckObject"}}
    chk --> right{{"→ RightObject"}}
    right --> ist(["IsTarget"])
    ist -.-> dance["Dance"]
    dance -.-> found["MarkFound<br/>found = true"]
    right -.-> next["NextDestination<br/>goal_index += 1"]
    search -.-> over["MissionOver: GoHome"]

    classDef cond fill:#fff3c4,stroke:#b08900,color:#000
    classDef act fill:#d6ecff,stroke:#1f6feb,color:#000
    classDef comp fill:#eee,stroke:#555,color:#000
    class obst,needs,notacq,notfound,left,ist cond
    class avoid,gh1,rc1,explore,gh2,rc2,mark,path,follow,inf,dance,found,next,over act
    class root,evit,bat,h2r,acq,etr,hae,search,nav,chk,right comp
```

## Classic view

Same tree, each parent pointing to all its children (left to right = order tried).

```mermaid
flowchart TD
    root{{"? Priorities"}}

    root --> evit{{"→ Evitement"}}
    evit --> obst(["ObstacleClose<br/>distance &lt; 0.4 m"])
    evit --> avoid["AvoidObstacle"]

    root --> bat{{"→ Battery"}}
    bat --> needs(["NeedsCharge<br/>on &lt; 0.2, off ≥ 0.95"])
    bat --> h2r{{"→* HomeToRecharge"}}
    h2r --> gh1["GoHome"]
    h2r --> rc1["Recharge"]

    root --> acq{{"→ Acquisition"}}
    acq --> notacq(["NotAcquired"])
    acq --> etr{{"→* ExploreThenRecharge"}}
    etr --> explore["ExploreMap<br/>until coverage = 1"]
    etr --> hae{{"→* HomeAfterExplore"}}
    hae --> gh2["GoHome"]
    hae --> rc2["Recharge"]
    etr --> mark["MarkAcquired<br/>acquisition_done = true"]

    root --> search{{"→ Search"}}
    search --> notfound(["NotFound"])
    search --> left(["DestinationsLeft<br/>goal_index &lt; 3"])
    search --> nav{{"→ Navigation"}}
    nav --> path["ComputePath"]
    nav --> follow["FollowPath<br/>until goal_distance &lt; 0.1 m"]
    nav --> inf["Inference"]
    nav --> chk{{"? CheckObject"}}
    chk --> right{{"→ RightObject"}}
    right --> ist(["IsTarget"])
    right --> dance["Dance"]
    right --> found["MarkFound<br/>found = true"]
    chk --> next["NextDestination<br/>goal_index += 1"]

    root --> over["MissionOver: GoHome"]

    classDef cond fill:#fff3c4,stroke:#b08900,color:#000
    classDef act fill:#d6ecff,stroke:#1f6feb,color:#000
    classDef comp fill:#eee,stroke:#555,color:#000
    class obst,needs,notacq,notfound,left,ist cond
    class avoid,gh1,rc1,explore,gh2,rc2,mark,path,follow,inf,dance,found,next,over act
    class root,evit,bat,h2r,acq,etr,hae,search,nav,chk,right comp
```
